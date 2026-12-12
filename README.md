<p align="left">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.png" width="450">
    <img alt="Operandi" src="assets/banner-light.png" width="450">
  </picture>
  
</p>

<p align="left"><code>/ˌɒpəˈrændi/</code>, a python library for building command-line apps and running reusable operations.</p>
<p align="left">
  <a href="https://github.com/carloslurquim/operandi/actions/workflows/ci.yml">
    <img alt="CI" src="https://github.com/carloslurquim/operandi/actions/workflows/ci.yml/badge.svg">
  </a>
  <a href="LICENSE">
    <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-0074FF.svg">
  </a>
  <a href="https://pypi.org/project/operandi/">
    <img alt="PyPI" src="https://img.shields.io/pypi/v/operandi.svg">
  </a>
  <a href="https://pypi.org/project/operandi/">
    <img alt="Python versions" src="https://img.shields.io/pypi/pyversions/operandi.svg">
  </a>
  <a href="https://pypi.org/project/operandi/">
    <img alt="Downloads" src="https://img.shields.io/pypi/dm/operandi.svg">
  </a>
</p>

Operandi provides typed command parameters, environment defaults, validation, prompts and Bash
completion. Its execution API runs functions, tasks and sequential workflows with shared context
and structured results. A separate console API handles terminal messages and presentation.

It uses python's *`argparse`*, supports Python 3.11 and newer, and has no required runtime
dependencies.

## Installation

From the repository root:

```console
python -m pip install .
```

For development, install the pinned test and quality tools:

```console
python -m pip install -e '.[dev]'
```

## Quick start

```python
import operandi

app = operandi.App("myapp", description="A small example CLI")


@app.command()
def hello(
    name: str,
    *,
    excited: bool = operandi.Option("--excited", default=False),
) -> None:
    ending = "!" if excited else "."
    print(f"Hello, {name}{ending}")


if __name__ == "__main__":
    raise SystemExit(app.run())
```

Save the example as `myapp.py`, then run `python myapp.py hello Ada --excited`. Use `--help` to
view the generated help. `Argument()` and `Option()` set explicit CLI metadata when needed.

## Run operations

```python
import operandi


def compile_project(context: operandi.ExecutionContext) -> str:
    return "build/app"


task = operandi.Task(
    "compile",
    compile_project,
    retry=operandi.RetryPolicy(max_attempts=3),
)
result = operandi.execute(task)

if result.status is operandi.ExecutionState.SUCCESS:
    print(result.value)
```

Use `await operandi.execute_async(...)` for awaitable actions.

See [Execution](docs/execution.md) for workflow, retry, timeout, cancellation and dry-run behavior.

## Documentation

- [CLI guide](docs/api.md): covers commands, parameters, prompts, hooks and console output.
- [Execution](docs/execution.md): describes results, workflow policies and cancellation semantics.
- [Architecture](docs/architecture.md): explains parser and execution boundaries.
- [Development](docs/development.md): lists setup and validation commands, with links to
  [repository conventions](docs/conventions.md) and [maintenance scripts](docs/scripts.md).
- [Repository structure](docs/structure.md): describes the package and tooling layout.
- [Changelog](CHANGELOG.md).

## License and author

Operandi is licensed under the [MIT License](LICENSE).

[*Author profile*](https://github.com/carloslurquim)
