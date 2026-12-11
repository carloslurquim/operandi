# Development

Operandi supports Python 3.11 and newer. CI tests Python 3.11 through 3.14. Runtime dependencies are
not required; the `dev` extra pins pytest, Ruff and mypy.

## Set up

```console
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
```

In Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`.

## Checks

Run these commands from the repository root:

```console
python -m pytest
ruff check .
ruff format --check .
python -m mypy src
bash tests/run.sh
```

The pytest suite covers the Python package and does not access the network. `tests/run.sh` runs the
shell tests for repository maintenance scripts. CI also checks shell syntax and style, GitHub
Actions workflows, Dependabot YAML and repository hygiene.

## Repository scripts

See [Conventions](conventions.md) for repository defaults and [Scripts](scripts.md) for
maintenance commands and their effects. The scripts do not install optional validators; CI installs
its validators in the runner.
