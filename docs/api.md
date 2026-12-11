# Command-line applications

Import supported names from `operandi`.

## Commands

```python
import operandi

app = operandi.App("dbtool", env_prefix="DBTOOL")
database = app.group("database")


@database.command()
def migrate(steps: list[int], *, force: bool = operandi.Option("--force", default=False)) -> None:
    print(f"Applying {len(steps)} steps; force={force}")


if __name__ == "__main__":
    raise SystemExit(app.run())
```

When saved as `dbtool.py`, run `python dbtool.py database migrate 1 2 --force`.

Register functions with `app.command()` or `group.command()`. Class commands can define `run()` or
`__call__()`. Operandi creates a new instance without constructor arguments for each invocation of
an instance method. Groups can be nested and commands or groups can have aliases.

Call `app.run()` after registering commands; it parses process arguments and returns an exit code
without calling `sys.exit`. Use `raise SystemExit(app.run())` in a script entry point. The async
counterpart `app.run_async(argv=None)` awaits async commands, lifecycle handlers and error handlers.

## Parameters and environment

An unmarked required positional parameter becomes an argument. A parameter with a default or a
keyword-only parameter becomes an option. `Argument()` and `Option()` declare metadata explicitly.
Both accept a converter, choices, an environment variable name, a required override, a validator,
`nargs` and a help metavar. Options can specify short and long flags, such as
`Option("-v", "--verbose")`.

Boolean options use flags by default. A negative flag can model an enabled-by-default value:
`Option("--no-cache", default=True)` starts true and becomes false when present. `list[T]`,
`tuple[T, ...]`, `set[T]` and `Sequence[T]` values accept one or more CLI values. Items are
converted to `T`; `Sequence[T]` is returned as a list.

With `env_prefix="MYAPP"`, a parameter's default environment name is
`MYAPP_GROUP_COMMAND_PARAMETER`; omit the group segment for a top-level command. An explicit `env=`
name takes precedence. A value supplied on the command line overrides its environment default.
Command functions can receive `ExecutionContext` by naming a parameter `ctx` or annotating it with
`operandi.ExecutionContext`.

## Prompts and console

`prompt()` converts and validates one value. `confirm()` returns a yes/no choice, and `choose()`
returns an item selected from a numbered list. `choose(default=...)` uses a one-based index. The
helpers accept an `input_fn` and output stream for embedding and tests.

```python
import operandi

port = operandi.prompt("Port", default=8000, type=int)
if operandi.confirm("Start the service?"):
    operandi.console.success(f"Listening on {port}")
```

The package-level `console` is ready to use. Create a separate `Console` to set output streams,
colors, symbols or a `Theme`. `table()`, `panel()` and `progress()` provide simple terminal
presentations.

## Configuration and hooks

Pass an immutable `AppConfig` to set options such as `prog` and `show_tracebacks`. Use
`App(name, description=..., version=..., env_prefix=...)` for common settings. Register a lifecycle
handler with `app.on(event, handler)`; use `run_async()` for asynchronous handlers. Events are
`app.started`, `command.started`, `command.completed`,
`command.failed` and `app.shutdown`. Handlers receive an `AppEvent` with the relevant command,
context, result and error.

Call `app.completion_script("bash")` to generate Bash completions. Operandi uses named loggers but
does not configure logging for the host application.

For operation results, retries, workflows and cancellation, see [Execution](execution.md).
