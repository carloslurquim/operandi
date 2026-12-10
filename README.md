<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/isotype-dark.svg" width="104">
    <source media="(prefers-color-scheme: light)" srcset="assets/brand/isotype-light.svg" width="104">
    <img alt="Carlos Lurqui monogram" src="assets/brand/isotype-light.svg" width="104">
  </picture>
</p>

<h1 align="center">template</h1>
<p align="center">A personal, language-agnostic GitHub template and maintenance toolkit.</p>
<p align="center">
  <a href="https://github.com/carloslurquim/template/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/carloslurquim/template/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-0074FF.svg"></a>
</p>
<p align="center"><a href="https://carloslurquim.github.io/template/">Documentation · English / Español</a></p>

## Purpose

`template` is the personal starting point and maintenance toolkit used by **Carlos Lurqui** for new software repositories. It provides reusable repository conventions, GitHub templates, personal brand assets and independent maintenance scripts without prescribing a language, runtime or framework.

## Contents

| Path             | Purpose                                                       |
| ---------------- | ------------------------------------------------------------- |
| `.github/`       | CI, issue forms, pull request template and dependency updates |
| `assets/brand/`  | Personal logo, monogram and banner variants                   |
| `docs/`          | Architecture, conventions, scripts and structure guides       |
| `scripts/`       | Local development and repository maintenance tools            |
| `src/`           | Source-code starting point                                    |
| `tests/`         | Tests for the included scripts                                |
| `template-site/` | This repository's bilingual documentation website             |
| Root files       | Git defaults, license and repository metadata                 |

## Start a repository

1. Select **Use this template** on GitHub.
2. Clone the new repository and replace its README and project documentation.
3. Keep only the directories and scripts that the project needs.
4. Adapt `.gitignore`, `.gitattributes`, the license and CI to the selected stack.

The `template-site/` directory and its Pages workflow belong to this repository. The publishing job is restricted to `carloslurquim/template`; remove the site and its npm Dependabot entry from derived repositories when they are not needed.

## Maintenance

| Command                                          | Purpose                                                        |
| ------------------------------------------------ | -------------------------------------------------------------- |
| `scripts/maintenance/gga.sh .`                   | Generate `.gitattributes` from files present in the repository |
| `scripts/maintenance/license-year.sh .`          | Update the MIT copyright year                                  |
| `scripts/maintenance/license-check.sh .`         | Check license text and copyright owner                         |
| `scripts/maintenance/workflow-check.sh --strict` | Validate GitHub Actions workflows                              |
| `scripts/maintenance/repo-check.sh .`            | Check repository structure and hygiene                         |
| `scripts/development/tree.sh .`                  | Print a compact directory tree                                 |
| `bash tests/run.sh`                              | Run the shell-script test suite                                |

See the [documentation](https://carloslurquim.github.io/template/) for details. The Markdown files in `docs/` are the source of truth; the website renders them directly from GitHub.

## Conventions

- Repository-facing documentation is written in English; `docs/es/` contains Spanish translations.
- Keep modules small and explicit. Avoid unnecessary abstractions and dependencies.
- Use the formatter and linter native to each project's language.
- Keep CI reproducible and limited to the supported toolchain.
- MIT is the default license, with **Carlos Lurqui** as copyright holder.

## License

[MIT](LICENSE) · Carlos Lurqui.

## Author

[github.com/carloslurquim](https://github.com/carloslurquim)
