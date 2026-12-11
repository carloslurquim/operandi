"""Shared parameter metadata and factories for CLI arguments and options."""

from __future__ import annotations

import argparse
import inspect
import types
import typing
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import Enum, StrEnum
from pathlib import Path
from typing import Any, cast, get_args, get_origin

from ..exceptions import ParameterError

MISSING = object()


class ParameterKind(StrEnum):
    """The two ways a Python command parameter is represented on the CLI."""

    ARGUMENT = "argument"
    OPTION = "option"


@dataclass(frozen=True, slots=True)
class Parameter:
    """Metadata for one CLI argument or option.

    ``Argument()`` and ``Option()`` are the usual constructors. A command annotation supplies the
    converter unless ``type`` is set. When ``required`` is unset, a missing default makes a regular
    parameter required. Boolean options are optional by default; a ``--no-`` flag defaults to
    ``True``, while other boolean flags default to ``False``.
    """

    kind: ParameterKind
    name: str = ""
    flags: tuple[str, ...] = ()
    default: Any = MISSING
    help: str | None = None
    annotation: Any = inspect.Parameter.empty
    converter: Callable[[Any], Any] | None = None
    choices: tuple[Any, ...] | None = None
    env: str | None = None
    required: bool | None = None
    validator: Callable[[Any], bool | str | None] | None = None
    nargs: int | str | None = None
    metavar: str | None = None
    is_flag: bool | None = None
    python_kind: inspect._ParameterKind = inspect.Parameter.POSITIONAL_OR_KEYWORD
    position: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.kind, ParameterKind):
            object.__setattr__(self, "kind", ParameterKind(self.kind))
        if self.kind is ParameterKind.ARGUMENT and self.flags:
            raise ValueError("Arguments do not accept option flag spellings")
        if self.kind is ParameterKind.OPTION and any(
            not flag.startswith("-") for flag in self.flags
        ):
            raise ValueError("Option flags must begin with '-' (for example, --verbose)")
        if self.choices is not None:
            object.__setattr__(self, "choices", tuple(self.choices))
        if self.nargs is not None and not (
            (isinstance(self.nargs, int) and self.nargs > 0)
            or (isinstance(self.nargs, str) and self.nargs in ("?", "*", "+"))
        ):
            raise ValueError("nargs must be a positive integer or one of '?', '*', '+'")
        if self.is_flag and self.kind is not ParameterKind.OPTION:
            raise ValueError("Only options can be flags")

    @property
    def display_name(self) -> str:
        """Human-readable parameter name for validation messages."""

        if self.kind is ParameterKind.OPTION:
            return ", ".join(self.flags) if self.flags else f"--{self.name.replace('_', '-')}"
        return self.metavar or self.name.upper()

    @property
    def is_boolean_flag(self) -> bool:
        """Whether the option should use an argparse store-true/store-false action."""

        if self.kind is not ParameterKind.OPTION:
            return False
        if self.is_flag is not None:
            return self.is_flag
        return self.value_type is bool

    @property
    def value_type(self) -> type[Any] | None:
        """Resolved scalar type used for conversion, when one is available."""

        if self.converter is not None:
            return self.converter if isinstance(self.converter, type) else None
        annotation = self.annotation
        if annotation is inspect.Parameter.empty or isinstance(annotation, str):
            if self.default is not MISSING and self.default is not None:
                return type(self.default)
            return str
        origin = get_origin(annotation)
        args = get_args(annotation)
        if origin is typing.Annotated and args:
            annotation = args[0]
            origin = get_origin(annotation)
            args = get_args(annotation)
        if origin in (typing.Union, types.UnionType):
            non_optional = [item for item in args if item is not type(None)]
            if len(non_optional) == 1:
                annotation = non_optional[0]
                origin = get_origin(annotation)
                args = get_args(annotation)
        if origin is typing.Literal and args:
            return type(args[0])
        if origin in (list, tuple, set, Sequence) and args:
            annotation = args[0]
        if isinstance(annotation, type):
            return annotation
        return str

    def convert(self, value: Any) -> Any:
        """Convert one supplied value using the explicit converter or annotation.

        Args:
            value: CLI string or one item from a multi-value parameter.

        Returns:
            The converted scalar. Collection parameters are assembled after parsing.

        Raises:
            argparse.ArgumentTypeError: If a converter raises ``TypeError`` or ``ValueError``, or
                boolean or enum parsing fails.
        """

        if value is None:
            return None
        if self.converter is not None:
            converter = self.converter
        else:
            annotation = self.annotation
            origin = get_origin(annotation)
            args = get_args(annotation)
            if origin is typing.Annotated and args:
                annotation = args[0]
            if origin is typing.Literal and args:
                annotation = type(args[0])
            if origin in (typing.Union, types.UnionType):
                non_optional = [item for item in args if item is not type(None)]
                if len(non_optional) == 1:
                    annotation = non_optional[0]
            origin = get_origin(annotation)
            args = get_args(annotation)
            if origin in (list, tuple, set, Sequence) and args:
                annotation = args[0]
            converter = annotation
            if converter is inspect.Parameter.empty or isinstance(converter, str):
                converter = (
                    type(self.default)
                    if self.default is not MISSING and self.default is not None
                    else str
                )
        if converter is bool:
            if isinstance(value, bool):
                return value
            normalized = str(value).strip().lower()
            if normalized in {"1", "true", "yes", "on"}:
                return True
            if normalized in {"0", "false", "no", "off"}:
                return False
            raise argparse.ArgumentTypeError(f"expected a boolean value, got {value!r}")
        if isinstance(converter, type) and issubclass(converter, Enum):
            try:
                return converter(value)
            except (TypeError, ValueError):
                try:
                    return converter[str(value)]
                except KeyError as error:
                    valid = ", ".join(member.name for member in converter)
                    raise argparse.ArgumentTypeError(
                        f"expected one of {valid}, got {value!r}"
                    ) from error
        if converter is Path:
            return Path(value)
        convert = cast(Callable[[Any], Any], converter)
        try:
            return convert(value)
        except (TypeError, ValueError, argparse.ArgumentTypeError) as error:
            raise argparse.ArgumentTypeError(str(error)) from error

    def validate(self, value: Any) -> Any:
        """Validate a converted value and normalize declared collection types.

        Args:
            value: Parsed value to check against required, choices and validator rules.

        Returns:
            The validated value, converted to the annotated collection shape when applicable.

        Raises:
            ParameterError: If a required value is absent or a choice or validator rejects it.
        """

        required = self.required
        if required is None:
            required = self.default is MISSING
        if value is None and required:
            source = f" or set {self.env}" if self.env else ""
            raise ParameterError(f"{self.display_name} is required{source}")
        if value is None:
            return value
        collection = _sequence_origin(self.annotation)
        if collection is not None:
            collection_items: tuple[Any, ...] | None = None
            if isinstance(value, (list, tuple, set)):
                collection_items = tuple(value)
            elif self.nargs is not None:
                collection_items = (value,)
            if collection_items is not None:
                if collection is tuple:
                    value = tuple(collection_items)
                elif collection is set:
                    value = set(collection_items)
                else:
                    value = list(collection_items)
        validated_items = value if isinstance(value, (list, tuple, set)) else (value,)
        for item in validated_items:
            if self.choices is not None and item not in self.choices:
                choices = ", ".join(repr(choice) for choice in self.choices)
                raise ParameterError(f"{self.display_name} must be one of: {choices}")
            if self.validator is not None:
                try:
                    verdict = self.validator(item)
                except (TypeError, ValueError) as error:
                    raise ParameterError(f"{self.display_name}: {error}") from error
                if isinstance(verdict, str):
                    raise ParameterError(f"{self.display_name}: {verdict}")
                if verdict is False:
                    raise ParameterError(f"{self.display_name} is invalid")
        return value


def _sequence_origin(annotation: Any) -> Any | None:
    """Return the supported collection origin, unwrapping Annotated and Optional."""

    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin is typing.Annotated and args:
        annotation = args[0]
        origin = get_origin(annotation)
        args = get_args(annotation)
    if origin in (typing.Union, types.UnionType):
        non_optional = [item for item in args if item is not type(None)]
        if len(non_optional) == 1:
            annotation = non_optional[0]
            origin = get_origin(annotation)
    return origin if origin in (list, tuple, set, Sequence) else None


def Argument(
    *,
    default: Any = MISSING,
    help: str | None = None,
    type: Callable[[Any], Any] | None = None,
    choices: Sequence[Any] | None = None,
    env: str | None = None,
    required: bool | None = None,
    validator: Callable[[Any], bool | str | None] | None = None,
    nargs: int | str | None = None,
    metavar: str | None = None,
) -> Parameter:
    """Declare an explicit positional parameter in a command signature.

    Args:
        default: Value used when no argument is supplied. Omit it for a required argument.
        help: Text shown beside the argument in help output.
        type: Converter; otherwise the command annotation determines the type.
        choices: Allowed converted values.
        env: Environment variable used as a default.
        required: Override whether a value is required.
        validator: Return ``False`` or an error message to reject a value.
        nargs: Number of values to parse; sequences infer ``+`` when omitted.
        metavar: Display name used in help output.

    Returns:
        Parameter metadata for the command signature.

    Raises:
        ValueError: If ``nargs`` is not a positive integer or an argparse-supported token.
    """

    return Parameter(
        kind=ParameterKind.ARGUMENT,
        default=default,
        help=help,
        converter=type,
        choices=tuple(choices) if choices is not None else None,
        env=env,
        required=required,
        validator=validator,
        nargs=nargs,
        metavar=metavar,
    )


def Option(
    *flags: str,
    default: Any = MISSING,
    help: str | None = None,
    type: Callable[[Any], Any] | None = None,
    choices: Sequence[Any] | None = None,
    env: str | None = None,
    required: bool | None = None,
    validator: Callable[[Any], bool | str | None] | None = None,
    nargs: int | str | None = None,
    metavar: str | None = None,
    is_flag: bool | None = None,
) -> Parameter:
    """Declare an explicit option in a command signature.

    Args:
        *flags: Option spellings, such as ``"-v"`` and ``"--verbose"``. If omitted, the command
            parameter name supplies a long flag.
        default: Value used when the option is absent. An omitted boolean default is ``False``, or
            ``True`` when a flag begins with ``--no-``.
        help: Text shown beside the option in help output.
        type: Converter; otherwise the command annotation determines the type.
        choices: Allowed converted values.
        env: Environment variable used as a default.
        required: Override whether the option is required; set ``True`` to require a boolean flag.
        validator: Return ``False`` or an error message to reject a value.
        nargs: Number of values accepted by the option.
        metavar: Display name used in help output.
        is_flag: Override whether a boolean option is treated as a flag.

    Returns:
        Parameter metadata for the command signature.

    Raises:
        ValueError: If a flag lacks a leading hyphen or ``nargs`` is invalid.
    """

    return Parameter(
        kind=ParameterKind.OPTION,
        flags=tuple(flags),
        default=default,
        help=help,
        converter=type,
        choices=tuple(choices) if choices is not None else None,
        env=env,
        required=required,
        validator=validator,
        nargs=nargs,
        metavar=metavar,
        is_flag=is_flag,
    )
