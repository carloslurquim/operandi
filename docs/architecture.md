# Architecture

Operandi separates command parsing, operation execution and terminal output. The package root
re-exports the supported API.

## CLI

`argparse` handles parsing, help, type conversion and nested subcommands. A small adapter turns
parser exits into return codes so `App.run()` does not terminate the host process. Functions and
class commands become the same `Command` representation, and `Argument()` and `Option()` create
metadata for a shared `Parameter` model.

## Execution

`execute()` and `execute_async()` use the same task and workflow models. A callable can run on its
own, or be wrapped in a `Task` to add policy. A `Workflow` runs children sequentially and records
their results in a shared `ExecutionContext`.

Async execution awaits returned awaitables. A synchronous Python call cannot be interrupted safely,
so its timeout is checked cooperatively and after the call returns. Async timeouts can cancel an
awaited operation. Cancellation through the context token is also cooperative.

## Console

`Console` writes to injected streams and uses a configurable `Theme`. The execution engine does not
print; applications decide whether and how to display results. `argparse` remains the parser, and
the console does not depend on a CLI app or workflow.

For the repository layout, see [Structure](structure.md). Development tools are configured in
`pyproject.toml`; [Development](development.md) lists the supported checks.
