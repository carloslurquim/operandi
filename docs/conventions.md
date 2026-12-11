# Repository conventions

These defaults apply to Operandi unless a tool or platform requires otherwise.

| Area | Convention |
| --- | --- |
| Documentation | English; concise README with detailed guides in `docs/`. |
| Python | Python 3.11+; Ruff lint and format; strict mypy. |
| Shell | Bash with explicit control flow; validate with ShellCheck and `shfmt`. |
| Dependencies | Standard library at runtime; dev tools support project checks. |
| Generated files | Keep build output, caches and local environments out of Git. |
| Text files | UTF-8, LF line endings and a final newline. |
| License | MIT, with Carlos Lurqui attribution. |
| CI | Test supported Python versions and repository maintenance checks. |

Docstrings describe individual API contracts. Markdown explains setup, usage, execution semantics
and repository maintenance without repeating those contracts. See [Development](development.md) for
the configured checks and [Structure](structure.md) for the repository layout.
