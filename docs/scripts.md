# Scripts

Scripts accept `--help`. Paths may contain spaces. They do not install packages or write outside the selected repository.

## Maintenance

| Script              | Usage                                | Effect                                                     |
| ------------------- | ------------------------------------ | ---------------------------------------------------------- |
| `gga.sh`            | `gga.sh [DIR] [--dry-run] [--yes]`   | Builds `.gitattributes` from tracked and non-ignored files |
| `license-year.sh`   | `license-year.sh [DIR] [--dry-run]`  | Updates the copyright year in `LICENSE`                    |
| `license-check.sh`  | `license-check.sh [DIR]`             | Checks MIT text, owner and year                            |
| `workflow-check.sh` | `workflow-check.sh [DIR] [--strict]` | Validates workflow YAML and Actions syntax                 |
| `repo-check.sh`     | `repo-check.sh [DIR]`                | Checks repository files, scripts, license and hygiene      |

`gga.sh` asks before replacing an existing `.gitattributes`; use `--yes` for unattended use. `--dry-run` prints the proposed content without writing it.

## Development

| Script         | Usage                               | Effect                            |
| -------------- | ----------------------------------- | --------------------------------- |
| `tree.sh`      | `tree.sh [DIR] [--depth N] [--all]` | Prints a compact directory tree   |
| `tests/run.sh` | `bash tests/run.sh`                 | Runs the shell-script test suites |

## Optional validators

| Tool         | Purpose                                  |
| ------------ | ---------------------------------------- |
| `shellcheck` | Shell static analysis                    |
| `shfmt`      | Shell formatting                         |
| `actionlint` | GitHub Actions validation                |
| `yamllint`   | YAML style and syntax                    |
| `zizmor`     | Optional offline workflow security audit |

The scripts report unavailable optional tools. They never install them automatically.
