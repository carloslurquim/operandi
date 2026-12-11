"""Public exception types used by Operandi."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .engine.models import ExecutionResult


class OperandiError(Exception):
    """Base class for library errors without a more specific built-in exception type."""


class CLIError(OperandiError):
    """A command-line definition error."""


class ParameterError(ValueError):
    """A parameter value could not be converted or validated."""


class PromptError(ValueError):
    """Interactive input could not be accepted within the configured attempts."""


class ExecutionCancelled(Exception):
    """Raised at a cooperative checkpoint after execution is cancelled."""


class ExecutionTimeout(TimeoutError):
    """An operation exceeded its declared timeout."""


class AsyncOperationError(TypeError):
    """An awaitable was returned by an action run through synchronous execution."""


class WorkflowExecutionError(OperandiError):
    """A workflow finished with one or more failed children.

    Args:
        failures: Results for the children that failed.

    Attributes:
        failures: Failed child results in workflow order.
    """

    def __init__(self, failures: Sequence[ExecutionResult]) -> None:
        self.failures = tuple(failures)
        names = ", ".join(result.name for result in self.failures)
        super().__init__(f"Workflow failed: {names}")
