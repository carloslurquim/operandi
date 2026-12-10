# Repository Structure

The layout is a starting point, not a required directory checklist. Keep only what a project uses and follow its native ecosystem where appropriate.

| Path                                            | Included here        | Purpose                                                         |
| ----------------------------------------------- | -------------------- | --------------------------------------------------------------- |
| `.github/`                                      | Yes                  | CI, issue forms, pull request template and update configuration |
| `assets/`                                       | Yes                  | Personal brand files; optional in derived projects              |
| `docs/`                                         | Yes                  | Technical guides and Spanish translations                       |
| `scripts/`                                      | Yes                  | Reusable Bash utilities                                         |
| `src/`                                          | Yes                  | Empty source-code starting point                                |
| `tests/`                                        | Yes                  | Tests for the included scripts                                  |
| `template-site/`                                | This repository only | Bilingual documentation website and its local tooling           |
| `README.md`                                     | Yes                  | Project overview and usage                                      |
| `LICENSE`                                       | Yes                  | MIT license                                                     |
| `.editorconfig`, `.gitattributes`, `.gitignore` | Yes                  | Editor and Git defaults                                         |

The documentation website and its Pages workflow are guarded for `carloslurquim/template`. A repository created from this template can remove `template-site/`, `.github/workflows/pages.yml` and the matching npm Dependabot entry without affecting its own website.
