"""Application configuration."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Immutable settings for an :class:`operandi.App` instance.

    Args:
        name: Application name used in help and environment-variable names.
        description: Text shown in top-level help.
        version: Optional value displayed by ``--version``.
        env_prefix: Prefix for derived parameter environment-variable names.
        prog: Program name shown by the parser; defaults to ``name``.
        show_tracebacks: Print command failure tracebacks to the error stream.

    Raises:
        ValueError: If ``name`` or a supplied ``env_prefix`` is empty or whitespace-only.
    """

    name: str
    description: str = ""
    version: str | None = None
    env_prefix: str | None = None
    prog: str | None = None
    show_tracebacks: bool = False

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Application name must not be empty")
        if self.env_prefix is not None and not self.env_prefix.strip():
            raise ValueError("Environment prefix must not be empty")
