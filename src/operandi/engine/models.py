"""Execution data models shared by synchronous and asynchronous runners."""

from __future__ import annotations

import contextlib
import logging
import threading
from collections.abc import Callable, Iterator, MutableMapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class ExecutionState(StrEnum):
    """Lifecycle states used by operations and workflow children."""

    PENDING = "pending"
    RUNNING = "running"
    RETRYING = "retrying"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class ErrorPolicy(StrEnum):
    """How a workflow responds to a failed child."""

    STOP = "stop"
    CONTINUE = "continue"


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """Retry settings for one task.

    ``max_attempts`` includes the first call. By default, tasks run once with no delay or backoff;
    when retries are enabled, ``Exception`` is retriable. Delay before each retry is calculated as
    ``delay * backoff ** (attempt - 1)``.

    Args:
        max_attempts: Total calls allowed, including the initial call.
        delay: Base wait between attempts, in seconds.
        backoff: Multiplier applied to each later delay; must be at least one.
        exceptions: Exception classes that permit another attempt.

    Raises:
        ValueError: If attempts, delay or backoff is outside its allowed range.
        TypeError: If ``exceptions`` is empty or contains a non-exception class.
    """

    max_attempts: int = 1
    delay: float = 0.0
    backoff: float = 1.0
    exceptions: tuple[type[Exception], ...] = (Exception,)

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if self.delay < 0:
            raise ValueError("delay must not be negative")
        if self.backoff < 1:
            raise ValueError("backoff must be at least 1")
        if not self.exceptions or not all(
            isinstance(error_type, type) and issubclass(error_type, Exception)
            for error_type in self.exceptions
        ):
            raise TypeError("exceptions must contain one or more Exception subclasses")


class CancellationToken:
    """Thread-safe cooperative cancellation flag shared through an execution context."""

    def __init__(self) -> None:
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._reason = "Execution was cancelled"

    @property
    def cancelled(self) -> bool:
        """Whether cancellation has been requested."""

        return self._event.is_set()

    @property
    def reason(self) -> str:
        """The first cancellation reason, if cancellation was requested."""

        with self._lock:
            return self._reason

    def cancel(self, reason: str = "Execution was cancelled") -> None:
        """Request cancellation; an existing reason is preserved."""

        with self._lock:
            if not self._event.is_set():
                self._reason = reason or "Execution was cancelled"
                self._event.set()

    def wait(self, timeout: float | None = None) -> bool:
        """Wait up to ``timeout`` seconds; return whether cancellation was requested."""

        return self._event.wait(timeout)


@dataclass(frozen=True, slots=True)
class ExecutionEvent:
    """Immutable event emitted by the engine to context listeners.

    Attributes:
        event: Transition or retry event name.
        operation: Name of the task or workflow.
        timestamp: UTC time when the event object was created.
        state: State associated with the event, if any.
        attempt: Current attempt number.
        error: Failure associated with the event, if any.
    """

    event: str
    operation: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    state: ExecutionState | None = None
    attempt: int = 0
    error: BaseException | None = None


@dataclass(slots=True)
class ExecutionContext:
    """State shared by actions, workflows and event listeners during execution.

    Attributes:
        data: Mutable values shared by the application and its operations.
        dry_run: Whether tasks use their declared dry-run actions.
        cancellation: Thread-safe token for cooperative cancellation.
        logger: Standard-library logger used by the engine.
        results: Completed operation results keyed by operation name.
    """

    data: MutableMapping[str, Any] = field(default_factory=dict)
    dry_run: bool = False
    cancellation: CancellationToken = field(default_factory=CancellationToken)
    logger: logging.Logger = field(default_factory=lambda: logging.getLogger("operandi"))
    results: MutableMapping[str, ExecutionResult] = field(default_factory=dict)
    _listeners: list[Callable[[ExecutionEvent], None]] = field(default_factory=list, repr=False)
    _deadline: float | None = field(default=None, init=False, repr=False)

    def cancel(self, reason: str = "Execution was cancelled") -> None:
        """Request cooperative cancellation for this context."""

        self.cancellation.cancel(reason)

    def check_cancelled(self) -> None:
        """Raise if cancellation is requested or the active operation deadline has passed.

        Raises:
            ExecutionCancelled: If the context's cancellation token is set.
            ExecutionTimeout: If the active deadline has passed.
        """

        if self.cancellation.cancelled:
            from ..exceptions import ExecutionCancelled

            raise ExecutionCancelled(self.cancellation.reason)
        if self._deadline is not None:
            import time

            if time.monotonic() >= self._deadline:
                from ..exceptions import ExecutionTimeout

                raise ExecutionTimeout("Operation exceeded its timeout")

    def value(self, name: str, default: Any = None) -> Any:
        """Return a recorded operation value by name.

        Args:
            name: Operation name used as the results key.
            default: Value returned when no result has that name.

        Returns:
            The recorded result value or ``default``.
        """

        result = self.results.get(name)
        return default if result is None else result.value

    def listen(self, handler: Callable[[ExecutionEvent], None]) -> Callable[[], None]:
        """Subscribe to events and return a function that removes the listener.

        Args:
            handler: Synchronous callback for immutable execution events.

        Returns:
            A callback that removes this listener. Listener exceptions do not stop execution.

        Raises:
            TypeError: If ``handler`` is not callable.
        """

        if not callable(handler):
            raise TypeError("handler must be callable")
        self._listeners.append(handler)

        def remove() -> None:
            with contextlib.suppress(ValueError):
                self._listeners.remove(handler)

        return remove

    def record(self, result: ExecutionResult) -> None:
        """Store an operation result under its name."""

        self.results[result.name] = result

    def _emit(self, event: ExecutionEvent) -> None:
        for handler in tuple(self._listeners):
            try:
                handler(event)
            except Exception:
                if self.logger.hasHandlers():
                    self.logger.exception("Execution event listener failed")

    @contextlib.contextmanager
    def _using_deadline(self, deadline: float | None) -> Iterator[None]:
        previous = self._deadline
        self._deadline = deadline
        try:
            yield
        finally:
            self._deadline = previous


Condition = bool | Callable[[ExecutionContext], bool]
Action = Callable[..., Any]


@dataclass(frozen=True, slots=True)
class Task:
    """A callable with execution policy and optional dry-run behavior.

    Args:
        name: Non-empty operation name used in results and events.
        action: Callable run for each attempt; it may receive the shared context as ``ctx`` or by
            annotating a parameter with ``ExecutionContext``.
        retry: Retry policy applied to failures from the action.
        timeout: Maximum seconds allowed for each attempt; must be positive when set.
        condition: Boolean or callable receiving context and returning a boolean, checked before the
            action runs.
        dry_run: Alternate action used when the execution context is in dry-run mode.

    Raises:
        ValueError: If ``name`` is empty or ``timeout`` is not positive.
        TypeError: If ``action`` or a supplied ``dry_run`` value is not callable.
    """

    name: str
    action: Action
    retry: RetryPolicy = field(default_factory=RetryPolicy)
    timeout: float | None = None
    condition: Condition = True
    dry_run: Action | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Task name must not be empty")
        if not callable(self.action):
            raise TypeError("Task action must be callable")
        if self.dry_run is not None and not callable(self.dry_run):
            raise TypeError("Task dry_run behavior must be callable")
        if self.timeout is not None and self.timeout <= 0:
            raise ValueError("timeout must be greater than zero")


@dataclass(frozen=True, slots=True)
class Workflow:
    """A sequential, optionally nested collection of operations.

    Args:
        name: Non-empty workflow name used in results and events.
        tasks: Callables, tasks or nested workflows run in order.
        error_policy: Stop at the first failed child or continue through remaining children.
        condition: Boolean or callable returning a boolean, checked before the children run.

    Raises:
        ValueError: If ``name`` is empty or ``error_policy`` is unsupported.
        TypeError: If a child is not callable, a task or a workflow.
    """

    name: str
    tasks: Sequence[WorkflowOperation]
    error_policy: ErrorPolicy = ErrorPolicy.STOP
    condition: Condition = True

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Workflow name must not be empty")
        object.__setattr__(self, "tasks", tuple(self.tasks))
        for operation in self.tasks:
            if not isinstance(operation, (Task, Workflow)) and not callable(operation):
                raise TypeError("Workflow children must be callable, Task, or Workflow objects")
        if not isinstance(self.error_policy, ErrorPolicy):
            object.__setattr__(self, "error_policy", ErrorPolicy(self.error_policy))


WorkflowOperation = Task | Workflow | Action


@dataclass(frozen=True, slots=True)
class ExecutionResult:
    """Structured outcome for a callable, task or workflow.

    Attributes:
        name: Operation name.
        status: Terminal lifecycle state.
        value: Returned value; for a workflow, a mapping of successful child values.
        error: Exception associated with a failed or cancelled operation, if any.
        started_at: UTC time when execution began.
        finished_at: UTC time when this result was created.
        attempts: Number of action attempts.
        state_history: Lifecycle states in transition order.
        children: Results for workflow children, including skipped or cancelled children.
        skipped_reason: Explanation when the operation was skipped.
    """

    name: str
    status: ExecutionState
    value: Any = None
    error: BaseException | None = None
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    finished_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    attempts: int = 0
    state_history: tuple[ExecutionState, ...] = (ExecutionState.PENDING,)
    children: tuple[ExecutionResult, ...] = ()
    skipped_reason: str | None = None

    @property
    def state(self) -> ExecutionState:
        """Alias for the terminal ``status``."""

        return self.status

    @property
    def succeeded(self) -> bool:
        """Whether the operation completed successfully."""

        return self.status is ExecutionState.SUCCESS

    @property
    def duration(self) -> float:
        """Elapsed wall-clock time in seconds."""

        return max(0.0, (self.finished_at - self.started_at).total_seconds())

    @property
    def ok(self) -> bool:
        """Whether the result is successful or intentionally skipped."""

        return self.status in (ExecutionState.SUCCESS, ExecutionState.SKIPPED)
