# Repository Conventions

These defaults describe how Carlos Lurqui organizes personal software repositories. A project's native ecosystem conventions take precedence when they are more appropriate.

| Area            | Default                                                                                  |
| --------------- | ---------------------------------------------------------------------------------------- |
| Documentation   | English; Spanish translations are kept in `docs/es/` when useful                         |
| Naming          | Descriptive names and small, focused modules                                             |
| Source layout   | Follow the language ecosystem; `src/` and `tests/` are starting points, not requirements |
| Shell           | Bash, explicit control flow and ShellCheck-clean scripts                                 |
| Formatting      | Use the formatter native to the language; the documentation site uses Prettier with tabs |
| Dependencies    | Add a dependency only when it provides a concrete benefit                                |
| Generated files | Keep build output, caches and local dependencies out of Git                              |
| Text files      | UTF-8, LF line endings and a final newline                                               |
| License         | MIT by default, copyright Carlos Lurqui                                                  |
| CI              | Validate the actual supported toolchain; avoid unrelated build matrices                  |

## Documentation scope

The root `README.md` explains the project and its shortest path to use. `docs/` contains technical material that is useful beyond the README. Remove inherited guidance that does not apply to a derived project.
