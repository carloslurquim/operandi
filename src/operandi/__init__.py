"""Operandi: the modus operandi of your CLI."""

from . import console as _console_module
from .cli import (
    App,
    AppEvent,
    AppEventName,
    Argument,
    Command,
    Group,
    Option,
    Parameter,
    ParameterKind,
    choose,
    confirm,
    prompt,
)
from .config import AppConfig
from .console import Console, Progress, Theme
from .engine import (
    CancellationToken,
    ErrorPolicy,
    ExecutionContext,
    ExecutionEngine,
    ExecutionEvent,
    ExecutionResult,
    ExecutionState,
    RetryPolicy,
    Task,
    Workflow,
    execute,
    execute_async,
)
from .exceptions import (
    AsyncOperationError,
    CLIError,
    ExecutionCancelled,
    ExecutionTimeout,
    OperandiError,
    ParameterError,
    PromptError,
    WorkflowExecutionError,
)

__version__ = "1.0.0"
console = _console_module.console

__all__ = [
    "App",
    "AppConfig",
    "AppEvent",
    "AppEventName",
    "Argument",
    "AsyncOperationError",
    "CLIError",
    "CancellationToken",
    "Command",
    "Console",
    "ErrorPolicy",
    "ExecutionCancelled",
    "ExecutionContext",
    "ExecutionEngine",
    "ExecutionEvent",
    "ExecutionResult",
    "ExecutionState",
    "ExecutionTimeout",
    "Group",
    "OperandiError",
    "Option",
    "Parameter",
    "ParameterError",
    "ParameterKind",
    "Progress",
    "PromptError",
    "RetryPolicy",
    "Task",
    "Theme",
    "Workflow",
    "WorkflowExecutionError",
    "__version__",
    "choose",
    "confirm",
    "console",
    "execute",
    "execute_async",
    "prompt",
]
