"""Small interactive input helpers backed by the standard library."""

from __future__ import annotations

import argparse
import getpass
import sys
from collections.abc import Callable, Sequence
from typing import Any, TextIO

from ..exceptions import PromptError
from .parameters import MISSING


def prompt(
    message: str,
    *,
    default: Any = MISSING,
    type: Callable[[Any], Any] = str,
    validator: Callable[[Any], bool | str | None] | None = None,
    secret: bool = False,
    input_fn: Callable[[str], str] | None = None,
    output: TextIO | None = None,
    max_attempts: int | None = None,
) -> Any:
    """Read one value, convert it and retry until it passes validation.

    Args:
        message: Prompt text.
        default: Value used when the response is empty; it is passed through ``type``.
        type: Converter for the entered value.
        validator: Return ``False`` or an error message to reject a converted value.
        secret: Use ``getpass`` for terminal input unless ``input_fn`` is supplied.
        input_fn: Optional replacement for interactive input, useful for tests.
        output: Terminal stream; defaults to ``sys.stderr``. With ``input_fn``, prompt text is
            passed to that callable.
        max_attempts: Maximum attempts, or ``None`` to keep asking until valid.

    Returns:
        The converted and validated value.

    Raises:
        ValueError: If ``max_attempts`` is less than one.
        PromptError: If the input is still invalid after the final attempt.
    """

    if max_attempts is not None and max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")
    stream = output if output is not None else sys.stderr
    suffix = f" [{default}]" if default is not MISSING else ""
    attempts = 0
    while max_attempts is None or attempts < max_attempts:
        attempts += 1
        raw = _read_input(f"{message}{suffix}: ", input_fn=input_fn, output=stream, secret=secret)
        if raw == "" and default is not MISSING:
            try:
                value = _convert(default, type)
            except (TypeError, ValueError, argparse.ArgumentTypeError) as error:
                print(f"Invalid value: {error}", file=stream)
                continue
        elif raw == "" and type is str:
            value = ""
        else:
            try:
                value = _convert(raw, type)
            except (TypeError, ValueError, argparse.ArgumentTypeError) as error:
                print(f"Invalid value: {error}", file=stream)
                continue
        if validator is not None:
            try:
                verdict = validator(value)
            except (TypeError, ValueError) as error:
                print(f"Invalid value: {error}", file=stream)
                continue
            if isinstance(verdict, str):
                print(f"Invalid value: {verdict}", file=stream)
                continue
            if verdict is False:
                print("Invalid value.", file=stream)
                continue
        return value
    raise PromptError(f"No valid value was entered for {message!r}")


def confirm(
    message: str,
    *,
    default: bool = False,
    input_fn: Callable[[str], str] | None = None,
    output: TextIO | None = None,
    max_attempts: int | None = None,
) -> bool:
    """Ask a yes/no question and return its boolean answer.

    Args:
        message: Prompt text.
        default: Answer used when the response is empty.
        input_fn: Optional replacement for interactive input, useful for tests.
        output: Terminal stream for the prompt; defaults to ``sys.stderr``.
        max_attempts: Maximum attempts, or ``None`` to keep asking until valid.

    Returns:
        The parsed answer, or ``default`` for an empty response.

    Raises:
        ValueError: If ``max_attempts`` is less than one.
        PromptError: If the response is still invalid after the final attempt.
    """

    if max_attempts is not None and max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")
    stream = output if output is not None else sys.stderr
    hint = "Y/n" if default else "y/N"
    attempts = 0
    while max_attempts is None or attempts < max_attempts:
        attempts += 1
        answer = (
            _read_input(
                f"{message} [{hint}] ",
                input_fn=input_fn,
                output=stream,
                secret=False,
            )
            .strip()
            .lower()
        )
        if answer == "":
            return default
        if answer in {"y", "yes"}:
            return True
        if answer in {"n", "no"}:
            return False
        print("Please answer yes or no.", file=stream)
    raise PromptError(f"No valid yes/no answer was entered for {message!r}")


def choose(
    message: str,
    choices: Sequence[Any],
    *,
    default: int | None = None,
    input_fn: Callable[[str], str] | None = None,
    output: TextIO | None = None,
    max_attempts: int | None = None,
) -> Any:
    """Display choices and return the selected item.

    Args:
        message: Prompt text shown after the numbered choices.
        choices: Non-empty options to display.
        default: One-based index selected for an empty response.
        input_fn: Optional replacement for interactive input, useful for tests.
        output: Stream for the list and prompt; defaults to ``sys.stderr``.
        max_attempts: Maximum attempts, or ``None`` to keep asking until valid.

    Returns:
        The item selected by its one-based index.

    Raises:
        ValueError: If ``choices`` is empty, ``default`` is out of range, or the attempt limit is
            less than one.
        PromptError: If no valid choice is entered within the attempt limit.
    """

    if not choices:
        raise ValueError("choices must not be empty")
    stream = output if output is not None else sys.stderr
    for index, choice in enumerate(choices, start=1):
        print(f"{index}. {choice}", file=stream)
    if default is not None and not 1 <= default <= len(choices):
        raise ValueError("default must be a one-based index within choices")

    def valid_index(value: int) -> bool | str:
        return True if 1 <= value <= len(choices) else f"choose a number from 1 to {len(choices)}"

    selected = prompt(
        message,
        default=default if default is not None else MISSING,
        type=int,
        validator=valid_index,
        input_fn=input_fn,
        output=stream,
        max_attempts=max_attempts,
    )
    if not isinstance(selected, int):
        raise TypeError("Choice must be an integer")
    return choices[selected - 1]


def _read_input(
    prompt_text: str,
    *,
    input_fn: Callable[[str], str] | None,
    output: TextIO,
    secret: bool,
) -> str:
    if input_fn is not None:
        return input_fn(prompt_text)
    if secret:
        return getpass.getpass(prompt_text, stream=output)
    print(prompt_text, end="", file=output, flush=True)
    return input()


def _convert(value: Any, converter: Callable[[Any], Any]) -> Any:
    if converter is not bool:
        return converter(value)
    normalized = str(value).strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"expected a boolean value, got {value!r}")
