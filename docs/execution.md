# Execution

`execute()` runs a callable, `Task` or `Workflow` synchronously. `execute_async()` uses the same
models and also awaits actions that return awaitables. Both return an `ExecutionResult` for normal
completion and ordinary action failures. If a synchronous action returns an awaitable, the result
fails with `AsyncOperationError`; use `execute_async()` for that action.

## Tasks and workflows

```python
import operandi


def compile_project(context: operandi.ExecutionContext) -> str:
    context.data["artifact"] = "build/app"
    return "build/app"


def run_tests(context: operandi.ExecutionContext) -> str:
    return f"tested {context.value('compile')}"


compile = operandi.Task(
    "compile",
    compile_project,
    retry=operandi.RetryPolicy(max_attempts=3, delay=0.2, backoff=2.0),
    timeout=30.0,
    dry_run=lambda ctx: "would compile build/app",
)
workflow = operandi.Workflow("build", [compile, run_tests])
result = operandi.execute(workflow)
```

A bare callable uses a task with default policy. `Task` adds retries, a per-attempt timeout, a
condition and optional dry-run behavior. Workflow children can be callables, tasks or nested
workflows. They run sequentially. The default `ErrorPolicy.STOP` skips remaining children after a
failure; `ErrorPolicy.CONTINUE` runs them and returns a failed workflow if any child failed.

A condition is a boolean or a callable that returns a boolean. A false condition skips the operation.
Async condition callables require `execute_async()`.

## Results and states

Use `result.status` to branch on completion. For a workflow, `result.children` preserves each
child outcome and `result.value` contains values from successful children. Later actions can read a
previous child's value from the shared context with `context.value(...)`.

The lifecycle states are `pending`, `running`, `retrying`, `success`, `failed`, `skipped` and
`cancelled`. A retry adds `retrying` and another `running` transition to the history. A false
condition or a task without dry-run behavior is `skipped`, not `success`.

Ordinary exceptions from operations are stored in `result.error`. A failed workflow stores a
`WorkflowExecutionError` there; it contains the failed child results. External cancellation of the
asyncio task running `execute_async()` raises `asyncio.CancelledError` to the caller.

## Retries

Configure retries on a `Task` with `RetryPolicy`. Only matching action exception types in `RetryPolicy.exceptions` are retried. Retry delays are
cancellable through the shared context token.

## Timeouts and cancellation

A task timeout applies to each attempt. A synchronous function cannot be pre-empted safely; the
engine checks the deadline at cooperative checkpoints and after the function returns. Call
`context.check_cancelled()` inside a long-running action to check both cancellation and its active
deadline.

For an awaited action, `execute_async()` can cancel the awaitable at its timeout. A synchronous
action run from `execute_async()` can still block the event loop. Cancelling the surrounding asyncio
task follows Python's `CancelledError` behavior.

Call `context.cancel(reason)` or `context.cancellation.cancel(reason)` to request cooperative
cancellation. The engine checks the token before operations, between workflow children and during
retry delays. A running action must check the token itself if it needs to stop before returning.

## Dry runs and events

With `dry_run=True`, a task runs only its declared `dry_run` callable. Without one, it is skipped;
the normal action is never invoked. Conditions are evaluated first. Skipped tasks do not stop a
workflow, but a failing dry-run action follows the workflow's error policy.

Register an event listener with `context.listen(handler)`. It receives immutable `ExecutionEvent`
objects for state transitions and retries, and the returned function removes the listener. The
engine uses the context's standard-library logger and does not print.

For command registration, parameter conversion and lifecycle hooks, see the [CLI guide](api.md).
