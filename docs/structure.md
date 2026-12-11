# Repository structure

| Path | Purpose |
| --- | --- |
| `src/operandi/` | Installable Python package and public API. |
| `tests/` | pytest coverage and shell tests for repository scripts. |
| `docs/` | CLI, execution, architecture and maintainer guides. |
| `scripts/` | Repository maintenance tools; not part of the installed package. |
| `.github/` | CI, issue and pull request templates, and Dependabot settings. |
| `assets/brand/` | Operandi wordmark and icon files. |
| `pyproject.toml` | Package metadata and Python test, lint, format and type-check settings. |

The root also contains the project README, changelog and MIT license. Repository scripts and brand
assets are not included in the runtime package.
