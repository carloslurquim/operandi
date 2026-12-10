# Architecture

`template` is a set of repository files and independent utilities. It is not a build system and does not define the toolchain of projects created from it.

## Components

| Path                   | Responsibility                              | Boundary                                           |
| ---------------------- | ------------------------------------------- | -------------------------------------------------- |
| `.github/`             | GitHub Actions and collaboration forms      | Hosted automation                                  |
| `assets/brand/`        | Personal identity assets                    | Optional in derived projects                       |
| `docs/`                | Repository conventions and technical guides | English source; Spanish translations in `docs/es/` |
| `scripts/lib/`         | Shared Bash helpers                         | No work when sourced                               |
| `scripts/development/` | Read-only developer utilities               | No repository changes                              |
| `scripts/maintenance/` | Repository maintenance and validation       | Operates on the selected target directory          |
| `src/`                 | Source-code starting point                  | No language or framework imposed                   |
| `tests/`               | Shell-script tests                          | Uses isolated temporary directories where needed   |
| `template-site/`       | This repository's documentation portal      | Published only from the canonical repository       |

## Design rules

- Prefer Bash and system utilities for simple repository tasks.
- Do not install packages automatically from maintenance scripts.
- Make file-writing operations previewable or explicitly confirmed.
- Keep generated output deterministic and scoped to the selected repository.
- Do not assume a language, compiler, runtime or package manager.
