"""Unified synchronous and asynchronous execution lifecycle."""

from __future__ import annotations

import asyncio
import inspect
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any, get_type_hints

from ..exceptions import (
    AsyncOperationError,
    ExecutionCancelled,
    ExecutionTimeout,
    WorkflowExecutionError,
)
from .models import (
    Action,
    CancellationToken,
    ErrorPolicy,
    ExecutionContext,
    ExecutionEvent,
    ExecutionResult,
    ExecutionState,
    RetryPolicy,
    Task,
    Workflow,
    WorkflowOperation,
)

_TERMINAL = {
    ExecutionState.SUCCESS,
    ExecutionState.FAILED,
    ExecutionState.SKIPPED,
    ExecutionState.CANCELLED,
}


class _Lifecycle:
    def __init__(self, name: str, context: ExecutionContext) -> None:
        self.name = name
        self.context = context
        self.started_at = datetime.now(UTC)
        self.history: list[ExecutionState] = [ExecutionState.PENDING]
        self.attempts = 0
        self.value: Any = None
        self.error: BaseException | None = None
        self.skipped_reason: str | None = None
        self.children: tuple[ExecutionResult, ...] = ()

    @property
    def state(self) -> ExecutionState:
        return self.history[-1]

    def transition(
        self,
        state: ExecutionState,
        *,
        attempt: int | None = None,
        error: BaseException | None = None,
    ) -> None:
        allowed = {
            ExecutionState.PENDING: {
                ExecutionState.RUNNING,
                ExecutionState.FAILED,
                ExecutionState.SKIPPED,
                ExecutionState.CANCELLED,
            },
            ExecutionState.RUNNING: _TERMINAL | {ExecutionState.RETRYING},
            ExecutionState.RETRYING: {ExecutionState.RUNNING, ExecutionState.CANCELLED},
        }
        if self.state in _TERMINAL or state not in allowed.get(self.state, set()):
            raise RuntimeError(f"Invalid execution transition: {self.state} -> {state}")
        self.history.append(state)
        if state is ExecutionState.RUNNING and self.state is ExecutionState.RUNNING:
            event = "operation_started"
        elif state is ExecutionState.RETRYING:
            event = "retrying"
        elif state in _TERMINAL:
            event = "operation_finished"
        else:
            event = "state_changed"
        self.context._emit(
            ExecutionEvent(
                event=event,
                operation=self.name,
                state=state,
                attempt=self.attempts if attempt is None else attempt,
                error=error,
            )
        )

    def result(self, status: ExecutionState) -> ExecutionResult:
        result = ExecutionResult(
            name=self.name,
            status=status,
            value=self.value,
            error=self.error,
            started_at=self.started_at,
            finished_at=datetime.now(UTC),
            attempts=self.attempts,
            state_history=tuple(self.history),
            children=self.children,
            skipped_reason=self.skipped_reason,
        )
        self.context.record(result)
        return result


class ExecutionEngine:
    """Run callables, tasks and workflows with a shared context.

    Args:
        context: Context reused by operations; a new context is created when omitted.
        dry_run: Override the context's dry-run setting when supplied.
    """

    def __init__(
        self,
        context: ExecutionContext | None = None,
        *,
        dry_run: bool | None = None,
    ) -> None:
        self.context = context or ExecutionContext()
        if dry_run is not None:
            self.context.dry_run = dry_run

    def run(self, operation: WorkflowOperation, *args: Any, **kwargs: Any) -> ExecutionResult:
        """Run a callable, task or workflow synchronously.

        Args:
            operation: Callable, ``Task`` or ``Workflow`` to execute.
            *args: Positional arguments passed to a callable or task action.
            **kwargs: Keyword arguments passed to a callable or task action.

        Returns:
            An ``ExecutionResult``; ordinary action failures are stored in ``error``.

        Raises:
            TypeError: If the operation is not callable or a workflow receives arguments.
        """

        if isinstance(operation, Workflow):
            if args or kwargs:
                raise TypeError("Workflow operations do not accept positional or keyword arguments")
            return self._run_workflow(operation)
        task = operation if isinstance(operation, Task) else _task_for_callable(operation)
        return self._run_task(task, args, kwargs)

    async def run_async(
        self,
        operation: WorkflowOperation,
        *args: Any,
        **kwargs: Any,
    ) -> ExecutionResult:
        """Run an operation, awaiting returned awaitables.

        Args:
            operation: Callable, ``Task`` or ``Workflow`` to execute.
            *args: Positional arguments passed to a callable or task action.
            **kwargs: Keyword arguments passed to a callable or task action.

        Returns:
            An ``ExecutionResult``; ordinary action failures are stored in ``error``.

        Raises:
            TypeError: If the operation is not callable or a workflow receives arguments.
            asyncio.CancelledError: If the caller or an in-flight operation is cancelled.
        """

        if isinstance(operation, Workflow):
            if args or kwargs:
                raise TypeError("Workflow operations do not accept positional or keyword arguments")
            return await self._run_workflow_async(operation)
        task = operation if isinstance(operation, Task) else _task_for_callable(operation)
        return await self._run_task_async(task, args, kwargs)

    def _run_task(
        self,
        task: Task,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
    ) -> ExecutionResult:
        lifecycle = _Lifecycle(task.name, self.context)
        try:
            self.context.check_cancelled()
        except ExecutionCancelled as error:
            lifecycle.error = error
            lifecycle.transition(ExecutionState.CANCELLED, error=error)
            return lifecycle.result(ExecutionState.CANCELLED)

        lifecycle.transition(ExecutionState.RUNNING)
        try:
            if not _condition_sync(task.condition, self.context):
                lifecycle.skipped_reason = "Condition evaluated to false"
                lifecycle.transition(ExecutionState.SKIPPED)
                return lifecycle.result(ExecutionState.SKIPPED)
        except ExecutionCancelled as error:
            lifecycle.error = error
            lifecycle.transition(ExecutionState.CANCELLED, error=error)
            return lifecycle.result(ExecutionState.CANCELLED)
        except Exception as error:
            lifecycle.error = error
            lifecycle.transition(ExecutionState.FAILED, error=error)
            return lifecycle.result(ExecutionState.FAILED)

        action = task.action
        if self.context.dry_run:
            if task.dry_run is None:
                lifecycle.skipped_reason = "No dry-run behavior was declared"
                lifecycle.transition(ExecutionState.SKIPPED)
                return lifecycle.result(ExecutionState.SKIPPED)
            action = task.dry_run

        policy = task.retry
        for attempt in range(1, policy.max_attempts + 1):
            try:
                self.context.check_cancelled()
                lifecycle.attempts = attempt
                deadline = time.monotonic() + task.timeout if task.timeout is not None else None
                with self.context._using_deadline(deadline):
                    value = _invoke_sync(action, args, kwargs, self.context)
                    self.context.check_cancelled()
                if deadline is not None and time.monotonic() >= deadline:
                    raise ExecutionTimeout(f"Task {task.name!r} exceeded {task.timeout:g}s")
            except ExecutionCancelled as error:
                lifecycle.error = error
                lifecycle.transition(ExecutionState.CANCELLED, attempt=attempt, error=error)
                return lifecycle.result(ExecutionState.CANCELLED)
            except Exception as error:
                lifecycle.error = error
                if attempt < policy.max_attempts and isinstance(error, policy.exceptions):
                    lifecycle.transition(ExecutionState.RETRYING, attempt=attempt, error=error)
                    if self.context.cancellation.wait(_retry_delay(policy, attempt)):
                        cancelled = ExecutionCancelled(self.context.cancellation.reason)
                        lifecycle.error = cancelled
                        lifecycle.transition(
                            ExecutionState.CANCELLED,
                            attempt=attempt,
                            error=cancelled,
                        )
                        return lifecycle.result(ExecutionState.CANCELLED)
                    lifecycle.transition(ExecutionState.RUNNING, attempt=attempt + 1)
                    continue
                lifecycle.transition(ExecutionState.FAILED, attempt=attempt, error=error)
                return lifecycle.result(ExecutionState.FAILED)
            else:
                lifecycle.value = value
                lifecycle.error = None
                lifecycle.transition(ExecutionState.SUCCESS, attempt=attempt)
                return lifecycle.result(ExecutionState.SUCCESS)

        raise RuntimeError("Retry loop completed without a terminal state")

    async def _run_task_async(
        self,
        task: Task,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
    ) -> ExecutionResult:
        lifecycle = _Lifecycle(task.name, self.context)
        try:
            self.context.check_cancelled()
        except ExecutionCancelled as error:
            lifecycle.error = error
            lifecycle.transition(ExecutionState.CANCELLED, error=error)
            return lifecycle.result(ExecutionState.CANCELLED)

        lifecycle.transition(ExecutionState.RUNNING)
        try:
            if not await _condition_async(task.condition, self.context):
                lifecycle.skipped_reason = "Condition evaluated to false"
                lifecycle.transition(ExecutionState.SKIPPED)
                return lifecycle.result(ExecutionState.SKIPPED)
        except ExecutionCancelled as error:
            lifecycle.error = error
            lifecycle.transition(ExecutionState.CANCELLED, error=error)
            return lifecycle.result(ExecutionState.CANCELLED)
        except asyncio.CancelledError as error:
            lifecycle.error = error
            lifecycle.transition(ExecutionState.CANCELLED, error=error)
            lifecycle.result(ExecutionState.CANCELLED)
            raise
        except Exception as error:
            lifecycle.error = error
            lifecycle.transition(ExecutionState.FAILED, error=error)
            return lifecycle.result(ExecutionState.FAILED)

        action = task.action
        if self.context.dry_run:
            if task.dry_run is None:
                lifecycle.skipped_reason = "No dry-run behavior was declared"
                lifecycle.transition(ExecutionState.SKIPPED)
                return lifecycle.result(ExecutionState.SKIPPED)
            action = task.dry_run

        policy = task.retry
        for attempt in range(1, policy.max_attempts + 1):
            try:
                self.context.check_cancelled()
                lifecycle.attempts = attempt
                deadline = time.monotonic() + task.timeout if task.timeout is not None else None
                with self.context._using_deadline(deadline):
                    value = await _invoke_async_with_timeout(
                        action,
                        args,
                        kwargs,
                        self.context,
                        task.timeout,
                    )
                    self.context.check_cancelled()
                if deadline is not None and time.monotonic() >= deadline:
                    raise ExecutionTimeout(f"Task {task.name!r} exceeded {task.timeout:g}s")
            except ExecutionCancelled as error:
                lifecycle.error = error
                lifecycle.transition(ExecutionState.CANCELLED, attempt=attempt, error=error)
                return lifecycle.result(ExecutionState.CANCELLED)
            except asyncio.CancelledError as error:
                lifecycle.error = error
                lifecycle.transition(ExecutionState.CANCELLED, attempt=attempt, error=error)
                lifecycle.result(ExecutionState.CANCELLED)
                raise
            except Exception as error:
                lifecycle.error = error
                if attempt < policy.max_attempts and isinstance(error, policy.exceptions):
                    lifecycle.transition(ExecutionState.RETRYING, attempt=attempt, error=error)
                    cancelled = await _async_retry_delay(
                        self.context.cancellation, _retry_delay(policy, attempt)
                    )
                    if cancelled:
                        cancellation = ExecutionCancelled(self.context.cancellation.reason)
                        lifecycle.error = cancellation
                        lifecycle.transition(
                            ExecutionState.CANCELLED,
                            attempt=attempt,
                            error=cancellation,
                        )
                        return lifecycle.result(ExecutionState.CANCELLED)
                    lifecycle.transition(ExecutionState.RUNNING, attempt=attempt + 1)
                    continue
                lifecycle.transition(ExecutionState.FAILED, attempt=attempt, error=error)
                return lifecycle.result(ExecutionState.FAILED)
            else:
                lifecycle.value = value
                lifecycle.error = None
                lifecycle.transition(ExecutionState.SUCCESS, attempt=attempt)
                return lifecycle.result(ExecutionState.SUCCESS)

        raise RuntimeError("Retry loop completed without a terminal state")

    def _run_workflow(self, workflow: Workflow) -> ExecutionResult:
        lifecycle = _Lifecycle(workflow.name, self.context)
        try:
            self.context.check_cancelled()
            if not _condition_sync(workflow.condition, self.context):
                lifecycle.skipped_reason = "Condition evaluated to false"
                lifecycle.transition(ExecutionState.SKIPPED)
                return lifecycle.result(ExecutionState.SKIPPED)
        except ExecutionCancelled as error:
            lifecycle.error = error
            lifecycle.transition(ExecutionState.CANCELLED, error=error)
            return lifecycle.result(ExecutionState.CANCELLED)
        except Exception as error:
            lifecycle.error = error
            lifecycle.transition(ExecutionState.FAILED, error=error)
            return lifecycle.result(ExecutionState.FAILED)

        lifecycle.transition(ExecutionState.RUNNING)
        children: list[ExecutionResult] = []
        failures: list[ExecutionResult] = []
        cancelled = False
        for index, operation in enumerate(workflow.tasks):
            if self.context.cancellation.cancelled:
                cancelled = True
                children.extend(
                    self._pending_result(child, ExecutionState.CANCELLED, "Workflow was cancelled")
                    for child in workflow.tasks[index:]
                )
                break
            child = self._run_child(operation)
            children.append(child)
            if child.status is ExecutionState.FAILED:
                failures.append(child)
                if workflow.error_policy is ErrorPolicy.STOP:
                    children.extend(
                        self._pending_result(
                            remaining, ExecutionState.SKIPPED, "Workflow stopped after a failure"
                        )
                        for remaining in workflow.tasks[index + 1 :]
                    )
                    break
            elif child.status is ExecutionState.CANCELLED:
                cancelled = True
                children.extend(
                    self._pending_result(
                        remaining, ExecutionState.CANCELLED, "Workflow was cancelled"
                    )
                    for remaining in workflow.tasks[index + 1 :]
                )
                break

        lifecycle.children = tuple(children)
        lifecycle.attempts = 1
        lifecycle.value = {
            child.name: child.value for child in children if child.status is ExecutionState.SUCCESS
        }
        if failures:
            workflow_error = WorkflowExecutionError(failures)
            lifecycle.error = workflow_error
            lifecycle.transition(ExecutionState.FAILED, error=workflow_error)
            return lifecycle.result(ExecutionState.FAILED)
        if cancelled:
            lifecycle.error = ExecutionCancelled(self.context.cancellation.reason)
            lifecycle.transition(ExecutionState.CANCELLED, error=lifecycle.error)
            return lifecycle.result(ExecutionState.CANCELLED)
        lifecycle.transition(ExecutionState.SUCCESS)
        return lifecycle.result(ExecutionState.SUCCESS)

    async def _run_workflow_async(self, workflow: Workflow) -> ExecutionResult:
        lifecycle = _Lifecycle(workflow.name, self.context)
        try:
            self.context.check_cancelled()
            if not await _condition_async(workflow.condition, self.context):
                lifecycle.skipped_reason = "Condition evaluated to false"
                lifecycle.transition(ExecutionState.SKIPPED)
                return lifecycle.result(ExecutionState.SKIPPED)
        except ExecutionCancelled as error:
            lifecycle.error = error
            lifecycle.transition(ExecutionState.CANCELLED, error=error)
            return lifecycle.result(ExecutionState.CANCELLED)
        except asyncio.CancelledError as error:
            lifecycle.error = error
            lifecycle.transition(ExecutionState.CANCELLED, error=error)
            lifecycle.result(ExecutionState.CANCELLED)
            raise
        except Exception as error:
            lifecycle.error = error
            lifecycle.transition(ExecutionState.FAILED, error=error)
            return lifecycle.result(ExecutionState.FAILED)

        lifecycle.transition(ExecutionState.RUNNING)
        children: list[ExecutionResult] = []
        failures: list[ExecutionResult] = []
        cancelled = False
        try:
            for index, operation in enumerate(workflow.tasks):
                if self.context.cancellation.cancelled:
                    cancelled = True
                    children.extend(
                        self._pending_result(
                            child,
                            ExecutionState.CANCELLED,
                            "Workflow was cancelled",
                        )
                        for child in workflow.tasks[index:]
                    )
                    break
                child = await self._run_child_async(operation)
                children.append(child)
                if child.status is ExecutionState.FAILED:
                    failures.append(child)
                    if workflow.error_policy is ErrorPolicy.STOP:
                        children.extend(
                            self._pending_result(
                                remaining,
                                ExecutionState.SKIPPED,
                                "Workflow stopped after a failure",
                            )
                            for remaining in workflow.tasks[index + 1 :]
                        )
                        break
                elif child.status is ExecutionState.CANCELLED:
                    cancelled = True
                    children.extend(
                        self._pending_result(
                            remaining,
                            ExecutionState.CANCELLED,
                            "Workflow was cancelled",
                        )
                        for remaining in workflow.tasks[index + 1 :]
                    )
                    break
        except asyncio.CancelledError as error:
            lifecycle.children = tuple(children)
            lifecycle.error = error
            lifecycle.attempts = 1
            lifecycle.transition(ExecutionState.CANCELLED, error=error)
            lifecycle.result(ExecutionState.CANCELLED)
            raise

        lifecycle.children = tuple(children)
        lifecycle.attempts = 1
        lifecycle.value = {
            child.name: child.value for child in children if child.status is ExecutionState.SUCCESS
        }
        if failures:
            workflow_error = WorkflowExecutionError(failures)
            lifecycle.error = workflow_error
            lifecycle.transition(ExecutionState.FAILED, error=workflow_error)
            return lifecycle.result(ExecutionState.FAILED)
        if cancelled:
            lifecycle.error = ExecutionCancelled(self.context.cancellation.reason)
            lifecycle.transition(ExecutionState.CANCELLED, error=lifecycle.error)
            return lifecycle.result(ExecutionState.CANCELLED)
        lifecycle.transition(ExecutionState.SUCCESS)
        return lifecycle.result(ExecutionState.SUCCESS)

    def _run_child(self, operation: WorkflowOperation) -> ExecutionResult:
        if isinstance(operation, Workflow):
            return self._run_workflow(operation)
        task = operation if isinstance(operation, Task) else _task_for_callable(operation)
        return self._run_task(task, (), {})

    async def _run_child_async(self, operation: WorkflowOperation) -> ExecutionResult:
        if isinstance(operation, Workflow):
            return await self._run_workflow_async(operation)
        task = operation if isinstance(operation, Task) else _task_for_callable(operation)
        return await self._run_task_async(task, (), {})

    def _pending_result(
        self,
        operation: WorkflowOperation,
        status: ExecutionState,
        reason: str,
    ) -> ExecutionResult:
        name = _operation_name(operation)
        lifecycle = _Lifecycle(name, self.context)
        lifecycle.skipped_reason = reason if status is ExecutionState.SKIPPED else None
        if status is ExecutionState.CANCELLED:
            lifecycle.error = ExecutionCancelled(self.context.cancellation.reason)
        lifecycle.transition(status, error=lifecycle.error)
        return lifecycle.result(status)


def _task_for_callable(operation: WorkflowOperation) -> Task:
    if not callable(operation):
        raise TypeError("operation must be callable, Task, or Workflow")
    name = _operation_name(operation)
    return Task(name=name, action=operation)


def _operation_name(operation: WorkflowOperation) -> str:
    if isinstance(operation, (Task, Workflow)):
        return operation.name
    name = getattr(operation, "__name__", None)
    if not name:
        name = operation.__class__.__name__
    return str(name).replace("_", "-")


def _context_parameter(action: Action) -> inspect.Parameter | None:
    try:
        signature = inspect.signature(action)
    except (TypeError, ValueError):
        return None
    try:
        hints = get_type_hints(action)
    except (NameError, TypeError, ValueError):
        hints = {}
    for name, parameter in signature.parameters.items():
        annotation = hints.get(name, parameter.annotation)
        if name == "ctx" or annotation is ExecutionContext:
            return parameter
    return None


def _with_context(
    action: Action,
    args: tuple[Any, ...],
    kwargs: Mapping[str, Any],
    context: ExecutionContext,
) -> tuple[tuple[Any, ...], dict[str, Any]]:
    arguments = list(args)
    keywords = dict(kwargs)
    parameter = _context_parameter(action)
    if parameter is None or parameter.name in keywords:
        return tuple(arguments), keywords
    try:
        signature = inspect.signature(action)
        positional_parameters = [
            item
            for item in signature.parameters.values()
            if item.kind
            in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]
        position = positional_parameters.index(parameter)
    except (TypeError, ValueError):
        position = -1
    if parameter.kind is inspect.Parameter.KEYWORD_ONLY:
        keywords[parameter.name] = context
    elif position >= 0:
        if position < len(arguments) and isinstance(arguments[position], ExecutionContext):
            return tuple(arguments), keywords
        if position <= len(arguments):
            arguments.insert(position, context)
        elif parameter.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD:
            keywords[parameter.name] = context
        else:
            raise TypeError("A positional-only context parameter must follow supplied arguments")
    return tuple(arguments), keywords


def _invoke_sync(
    action: Action,
    args: tuple[Any, ...],
    kwargs: Mapping[str, Any],
    context: ExecutionContext,
) -> Any:
    call_args, call_kwargs = _with_context(action, args, kwargs, context)
    value = action(*call_args, **call_kwargs)
    if inspect.isawaitable(value):
        close = getattr(value, "close", None)
        if callable(close):
            close()
        raise AsyncOperationError(
            "Synchronous execution received an awaitable; use execute_async() instead"
        )
    return value


async def _invoke_async(
    action: Action,
    args: tuple[Any, ...],
    kwargs: Mapping[str, Any],
    context: ExecutionContext,
) -> Any:
    call_args, call_kwargs = _with_context(action, args, kwargs, context)
    value = action(*call_args, **call_kwargs)
    if inspect.isawaitable(value):
        return await value
    return value


async def _invoke_async_with_timeout(
    action: Action,
    args: tuple[Any, ...],
    kwargs: Mapping[str, Any],
    context: ExecutionContext,
    timeout: float | None,
) -> Any:
    if timeout is None:
        return await _invoke_async(action, args, kwargs, context)
    timeout_context = asyncio.timeout(timeout)
    try:
        async with timeout_context:
            value = await _invoke_async(action, args, kwargs, context)
    except TimeoutError as error:
        if timeout_context.expired():
            raise ExecutionTimeout(f"Operation exceeded {timeout:g}s") from error
        raise
    return value


def _condition_sync(
    condition: bool | Callable[[ExecutionContext], Any], context: ExecutionContext
) -> bool:
    if not callable(condition):
        return condition
    value = _invoke_sync(condition, (), {}, context)
    if not isinstance(value, bool):
        raise TypeError("A condition must return bool")
    return value


async def _condition_async(
    condition: bool | Callable[[ExecutionContext], Any],
    context: ExecutionContext,
) -> bool:
    if not callable(condition):
        return condition
    value = await _invoke_async(condition, (), {}, context)
    if not isinstance(value, bool):
        raise TypeError("A condition must return bool")
    return value


def _retry_delay(policy: RetryPolicy, attempt: int) -> float:
    return policy.delay * policy.backoff ** (attempt - 1)


async def _async_retry_delay(token: CancellationToken, delay: float) -> bool:
    deadline = time.monotonic() + delay
    while True:
        if token.cancelled:
            return True
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return token.cancelled
        await asyncio.sleep(min(remaining, 0.05))


def execute(
    operation: WorkflowOperation,
    *args: Any,
    context: ExecutionContext | None = None,
    dry_run: bool | None = None,
    **kwargs: Any,
) -> ExecutionResult:
    """Execute a callable, task or workflow synchronously.

    Args:
        operation: Callable, ``Task`` or ``Workflow`` to execute.
        *args: Positional arguments passed to a callable or task action.
        context: Context shared by the operation and its workflow children.
        dry_run: Override the context's dry-run setting when supplied.
        **kwargs: Keyword arguments passed to a callable or task action.

    Returns:
        An ``ExecutionResult``; ordinary action failures are stored in ``error``.

    Raises:
        TypeError: If the operation is not callable or a workflow receives arguments.
    """

    return ExecutionEngine(context, dry_run=dry_run).run(operation, *args, **kwargs)


async def execute_async(
    operation: WorkflowOperation,
    *args: Any,
    context: ExecutionContext | None = None,
    dry_run: bool | None = None,
    **kwargs: Any,
) -> ExecutionResult:
    """Execute a callable, task or workflow that may include awaitable actions.

    Synchronous actions run on the event loop and can block it.

    Args:
        operation: Callable, ``Task`` or ``Workflow`` to execute.
        *args: Positional arguments passed to a callable or task action.
        context: Context shared by the operation and its workflow children.
        dry_run: Override the context's dry-run setting when supplied.
        **kwargs: Keyword arguments passed to a callable or task action.

    Returns:
        An ``ExecutionResult``; ordinary action failures are stored in ``error``.

    Raises:
        TypeError: If the operation is not callable or a workflow receives arguments.
        asyncio.CancelledError: If the caller or an in-flight operation is cancelled.
    """

    return await ExecutionEngine(context, dry_run=dry_run).run_async(operation, *args, **kwargs)
