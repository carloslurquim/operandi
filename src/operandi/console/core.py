"""Terminal presentation primitives independent of CLI parsing and execution."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TextIO


@dataclass(frozen=True, slots=True)
class Theme:
    """Semantic colors and symbols used by a :class:`Console`.

    Attributes:
        colors: ANSI prefixes keyed by message or border category.
        symbols: Display characters keyed by message or border category.
    """

    colors: Mapping[str, str] = field(
        default_factory=lambda: {
            "info": "\x1b[36m",
            "success": "\x1b[32m",
            "warning": "\x1b[33m",
            "error": "\x1b[31m",
            "muted": "\x1b[90m",
            "border": "\x1b[90m",
        }
    )
    symbols: Mapping[str, str] = field(
        default_factory=lambda: {
            "info": "\u2139",
            "success": "✓",
            "warning": "⚠",
            "error": "✗",
            "bullet": "•",
            "vertical": "│",
            "horizontal": "─",
            "corner": "┌",
            "corner_bottom": "└",
            "top_right": "┐",
            "bottom_right": "┘",
            "junction": "┼",
        }
    )

    @classmethod
    def plain(cls) -> Theme:
        """Return a theme with no ANSI colors and ASCII symbols."""

        return cls(
            colors={},
            symbols={
                "info": "i",
                "success": "+",
                "warning": "!",
                "error": "x",
                "bullet": "-",
                "vertical": "|",
                "horizontal": "-",
                "corner": "+",
                "corner_bottom": "+",
                "top_right": "+",
                "bottom_right": "+",
                "junction": "+",
            },
        )


class Console:
    """Write terminal output to configurable streams with optional color and symbols.

    Args:
        file: Stream for ordinary output; defaults to ``sys.stdout``.
        error_file: Stream for warnings and errors; defaults to ``sys.stderr``.
        theme: Semantic colors and symbols; defaults to ``Theme()``.
        color: Enable ANSI color, or detect it from environment and stream when unset.
        symbols: Enable theme symbols, or detect UTF support from the stream when unset.
        width: Optional target width for ``panel()`` output.
    """

    def __init__(
        self,
        file: TextIO | None = None,
        *,
        error_file: TextIO | None = None,
        theme: Theme | None = None,
        color: bool | None = None,
        symbols: bool | None = None,
        width: int | None = None,
    ) -> None:
        self.file = file if file is not None else sys.stdout
        self.error_file = error_file if error_file is not None else sys.stderr
        self.theme = theme or Theme()
        self.color = self._detect_color() if color is None else color
        self.symbols = self._detect_symbols() if symbols is None else symbols
        self.width = width

    def _detect_color(self) -> bool:
        if os.environ.get("NO_COLOR") is not None or os.environ.get("TERM") == "dumb":
            return False
        if os.environ.get("FORCE_COLOR"):
            return True
        return bool(getattr(self.file, "isatty", lambda: False)())

    def _detect_symbols(self) -> bool:
        encoding = getattr(self.file, "encoding", None) or ""
        return "utf" in encoding.lower()

    def _symbol(self, name: str) -> str:
        if self.symbols:
            return self.theme.symbols.get(name, "")
        return Theme.plain().symbols.get(name, "")

    def _style(self, text: str, name: str) -> str:
        color = self.theme.colors.get(name, "") if self.color else ""
        return f"{color}{text}\x1b[0m" if color else text

    def print(
        self,
        *values: object,
        sep: str = " ",
        end: str = "\n",
        file: TextIO | None = None,
        flush: bool = False,
    ) -> None:
        """Print values to the console's standard or error stream."""

        stream = self.file if file is None else file
        print(*values, sep=sep, end=end, file=stream, flush=flush)

    def _message(self, kind: str, message: object, *, file: TextIO | None = None) -> None:
        symbol = self._symbol(kind)
        prefix = f"{symbol} " if symbol else ""
        text = f"{prefix}{message}"
        self.print(self._style(text, kind), file=file)

    def info(self, message: object) -> None:
        """Print an informational message."""

        self._message("info", message)

    def success(self, message: object) -> None:
        """Print a success message."""

        self._message("success", message)

    def warning(self, message: object) -> None:
        """Print a warning to the error stream."""

        self._message("warning", message, file=self.error_file)

    def error(self, message: object) -> None:
        """Print an error to the error stream."""

        self._message("error", message, file=self.error_file)

    def table(
        self,
        headers: Sequence[object],
        rows: Iterable[Sequence[object]],
        *,
        title: str | None = None,
        file: TextIO | None = None,
    ) -> str:
        """Render and print a plain-text table.

        Args:
            headers: Column labels; at least one is required.
            rows: Row values in header order.
            title: Optional text printed above the table.
            file: Output stream; defaults to the console's standard stream.

        Returns:
            The rendered table text.

        Raises:
            ValueError: If there are no headers or a row has the wrong number of cells.
        """

        header_text = [str(value) for value in headers]
        body = [[str(value) for value in row] for row in rows]
        if any(len(row) != len(header_text) for row in body):
            raise ValueError("Each table row must have the same number of cells as headers")
        if not header_text:
            raise ValueError("A table must have at least one header")
        widths = [
            max([len(header_text[index]), *(len(row[index]) for row in body)])
            for index in range(len(header_text))
        ]
        symbols = self.theme.symbols if self.symbols else Theme.plain().symbols
        junction = symbols.get("junction", "+")
        horizontal = symbols.get("horizontal", "-")
        vertical = symbols.get("vertical", "|")
        top_left = symbols.get("corner", "+")
        top_right = symbols.get("top_right", "+")
        bottom_left = symbols.get("corner_bottom", "+")
        bottom_right = symbols.get("bottom_right", "+")

        def rule(left: str, middle: str, right: str) -> str:
            return left + middle.join(horizontal * (width + 2) for width in widths) + right

        def line(cells: Sequence[str]) -> str:
            return (
                vertical
                + vertical.join(
                    f" {cell:<{width}} " for cell, width in zip(cells, widths, strict=True)
                )
                + vertical
            )

        output = [title] if title else []
        output.extend([rule(top_left, horizontal, top_right), line(header_text)])
        output.append(rule(junction, horizontal, junction))
        output.extend(line(row) for row in body)
        output.append(rule(bottom_left, horizontal, bottom_right))
        rendered = "\n".join(output)
        self.print(rendered, file=file)
        return rendered

    def panel(
        self,
        content: object,
        *,
        title: str | None = None,
        file: TextIO | None = None,
    ) -> str:
        """Render and print content inside a simple border.

        Args:
            content: Value converted to text and split into lines.
            title: Optional first line inside the border.
            file: Output stream; defaults to the console's standard stream.

        Returns:
            The rendered panel text.
        """

        lines = str(content).splitlines() or [""]
        if title:
            lines.insert(0, title)
        inner_width = max(1, max((len(line) for line in lines), default=0))
        if self.width is not None:
            inner_width = min(inner_width, max(1, self.width - 4))
        symbols = self.theme.symbols if self.symbols else Theme.plain().symbols
        top_left = symbols.get("corner", "+")
        top_right = symbols.get("top_right", "+")
        bottom_left = symbols.get("corner_bottom", "+")
        bottom_right = symbols.get("bottom_right", "+")
        vertical = symbols.get("vertical", "|")
        horizontal = symbols.get("horizontal", "-")
        output = [top_left + horizontal * (inner_width + 2) + top_right]
        for line in lines:
            wrapped = [
                line[index : index + inner_width] for index in range(0, len(line), inner_width)
            ] or [""]
            output.extend(f"{vertical} {part:<{inner_width}} {vertical}" for part in wrapped)
        output.append(bottom_left + horizontal * (inner_width + 2) + bottom_right)
        rendered = "\n".join(output)
        self.print(rendered, file=file)
        return rendered

    def progress(
        self,
        total: int,
        *,
        label: str = "",
        width: int = 24,
        file: TextIO | None = None,
    ) -> Progress:
        """Create a progress indicator.

        Args:
            total: Maximum completed count; zero is allowed.
            label: Optional text printed before the bar.
            width: Number of characters reserved for the bar.
            file: Output stream; defaults to the console's standard stream.

        Returns:
            A ``Progress`` object that can be updated or used as a context manager.

        Raises:
            ValueError: If ``total`` is negative or ``width`` is less than one.
        """

        return Progress(self, total, label=label, width=width, file=file)


class Progress:
    """Progress indicator returned by ``Console.progress``.

    Args:
        console: Console used for rendering.
        total: Maximum completed count; zero is allowed.
        label: Optional text printed before the bar.
        width: Number of characters reserved for the bar.
        file: Output stream; defaults to the console's standard stream.

    Raises:
        ValueError: If ``total`` is negative or ``width`` is less than one.
    """

    def __init__(
        self,
        console: Console,
        total: int,
        *,
        label: str = "",
        width: int = 24,
        file: TextIO | None = None,
    ) -> None:
        if total < 0:
            raise ValueError("Progress total must not be negative")
        if width < 1:
            raise ValueError("Progress width must be at least 1")
        self.console = console
        self.total = total
        self.label = label
        self.width = width
        self.file = file if file is not None else console.file
        self.current = 0
        self._finished = False
        self._tty = bool(getattr(self.file, "isatty", lambda: False)())

    def __enter__(self) -> Progress:
        self._render()
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if exc_type is None:
            self.finish()
        elif self._tty:
            self.console.print(file=self.file)

    def update(self, current: int) -> None:
        """Set the completed count and redraw the indicator.

        Args:
            current: New completed count, capped at ``total``.

        Raises:
            ValueError: If ``current`` is negative.
            RuntimeError: If the indicator has already been finished.
        """

        if self._finished:
            raise RuntimeError("Progress indicator is already finished")
        if current < 0:
            raise ValueError("Progress count must not be negative")
        self.current = min(current, self.total)
        self._render()

    def advance(self, amount: int = 1) -> None:
        """Increment the completed count.

        Args:
            amount: Non-negative increment; the count is capped at ``total``.

        Raises:
            ValueError: If ``amount`` is negative.
            RuntimeError: If the indicator has already been finished.
        """

        if amount < 0:
            raise ValueError("Progress increment must not be negative")
        self.update(self.current + amount)

    def finish(self) -> None:
        """Mark the indicator complete and terminate its output line."""

        if not self._finished:
            self.current = self.total
            self._render()
            if self._tty:
                self.console.print(file=self.file)
            self._finished = True

    def _render(self) -> None:
        ratio = 1.0 if self.total == 0 else self.current / self.total
        filled = round(self.width * ratio)
        bar = "=" * filled + " " * (self.width - filled)
        prefix = f"{self.label} " if self.label else ""
        text = f"{prefix}[{bar}] {self.current}/{self.total}"
        self.console.print(text, end="\r" if self._tty else "\n", file=self.file, flush=self._tty)


console = Console()
