# Repository scripts

Run these commands from the repository root. They do not install tools or dependencies.

| Command | Purpose |
| --- | --- |
| `scripts/maintenance/gga.sh . --dry-run` | Preview generated `.gitattributes` rules. |
| `scripts/maintenance/license-year.sh . --dry-run` | Preview the copyright-year update to `LICENSE` or `LICENSE.txt`. |
| `scripts/maintenance/license-check.sh .` | Check MIT text, Carlos Lurqui attribution and copyright year. Read-only. |
| `scripts/maintenance/workflow-check.sh . --strict` | Validate workflows; strict mode requires `actionlint`. `yamllint` and offline `zizmor` run when available. |
| `scripts/maintenance/repo-check.sh .` | Check repository files, scripts, license, assets and Git whitespace. Workflows are included by default. |
| `scripts/development/tree.sh . --depth 3` | Print a directory tree. Add `--all` to include hidden paths. |
| `bash tests/run.sh` | Run shell tests for repository scripts; it does not run pytest. |

Without `--dry-run`, `gga.sh` writes `.gitattributes` and asks before replacing an existing file;
`--yes` skips the prompt. `repo-check.sh` accepts `--skip-workflows`. CI installs the validators it
uses. See [Development](development.md) for Python setup and checks.
