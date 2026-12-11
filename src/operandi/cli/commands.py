"""Command and group definitions normalized for the application parser."""

from __future__ import annotations

import inspect
import re
import textwrap
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any, get_type_hints

from ..engine.models import ExecutionContext
from ..exceptions import CLIError
from .parameters import MISSING, Parameter, ParameterKind, _sequence_origin

_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


@dataclass(frozen=True, slots=True)
class Command:
    """Normalized command definition used by the application parser.

    Apps normally create commands through ``App.command()`` or ``Group.command()``.

    Attributes:
        name: CLI name of the command.
        callback: Callable invoked after parsing.
        parameters: Parsed parameter definitions in signature order.
        help: Short description shown in command listings.
        aliases: Alternative names accepted by the parser.
        context_name: Callback parameter used for the execution context, if declared.
        context_kind: Kind of the context parameter in the callback signature.
        context_position: Position of a positional-only context parameter.
    """

    name: str
    callback: Callable[..., Any]
    parameters: tuple[Parameter, ...]
    help: str = ""
    aliases: tuple[str, ...] = ()
    context_name: str | None = None
    context_kind: inspect._ParameterKind | None = None
    context_position: int | None = None

    def invoke(self, values: dict[str, Any], context: ExecutionContext) -> Any:
        """Call the target with parsed values and its optional execution context.

        Args:
            values: Parsed and validated values keyed by command parameter name.
            context: Context shared by this application run.

        Returns:
            The value returned by the command target.
        """

        positional: dict[int, Any] = {}
        keywords: dict[str, Any] = {}
        for parameter in self.parameters:
            value = values[parameter.name]
            if parameter.python_kind is inspect.Parameter.POSITIONAL_ONLY:
                positional[parameter.position] = value
            else:
                keywords[parameter.name] = value
        if self.context_name is not None:
            if self.context_kind is inspect.Parameter.POSITIONAL_ONLY:
                assert self.context_position is not None
                positional[self.context_position] = context
            else:
                keywords[self.context_name] = context
        args = tuple(positional[index] for index in sorted(positional))
        return self.callback(*args, **keywords)


class Group:
    """A namespace for commands or nested groups.

    Use ``App.group()`` or a parent group's ``group()`` method to attach it to an app.

    Args:
        name: CLI name of the group.
        help: Description shown in group help.
        aliases: Alternative names accepted by the parser.

    Raises:
        CLIError: If the name or an alias is invalid, or an alias duplicates the group name or
            another alias.
    """

    def __init__(
        self,
        name: str,
        *,
        help: str = "",
        aliases: tuple[str, ...] = (),
    ) -> None:
        self.name = _validate_name(name, "group")
        self.help = help
        self.aliases = _validate_aliases(aliases, self.name)
        self._entries: list[Command | Group] = []

    @property
    def entries(self) -> tuple[Command | Group, ...]:
        """Registered children in declaration order."""

        return tuple(self._entries)

    def command(
        self,
        target: Any = None,
        *,
        name: str | None = None,
        help: str | None = None,
        aliases: tuple[str, ...] = (),
    ) -> Any:
        """Register a function, callable object, or command class.

        Args:
            target: Command target. Omit it to use this method as a decorator.
            name: CLI name; defaults to the target's name.
            help: Override the first docstring line used for short help.
            aliases: Alternative command names accepted by the parser.

        Returns:
            The original target, so registration can be used as a decorator.

        Raises:
            CLIError: If the target or its command name is invalid or already registered.
        """

        def register(value: Any) -> Any:
            command = _build_command(value, name=name, help=help, aliases=aliases)
            self._add_entry(command)
            return value

        return register if target is None else register(target)

    def group(
        self,
        name: str,
        *,
        help: str = "",
        aliases: tuple[str, ...] = (),
    ) -> Group:
        """Create a nested group and attach it to this group.

        Args:
            name: CLI name of the child group.
            help: Description shown in group help.
            aliases: Alternative names accepted by the parser.

        Returns:
            The registered child group.

        Raises:
            CLIError: If the name or aliases conflict with existing entries.
        """

        group = Group(name, help=help, aliases=aliases)
        self._add_entry(group)
        return group

    def _add_entry(self, entry: Command | Group) -> None:
        names = {entry.name, *entry.aliases}
        existing = {item.name for item in self._entries}
        existing.update(alias for item in self._entries for alias in item.aliases)
        duplicate = names & existing
        if duplicate:
            raise CLIError(f"Duplicate command or group name: {', '.join(sorted(duplicate))}")
        self._entries.append(entry)


def _build_command(
    target: Any,
    *,
    name: str | None = None,
    help: str | None = None,
    aliases: tuple[str, ...] = (),
) -> Command:
    callback, signature, doc = _command_target(target)
    command_name = _validate_name(name or _target_name(target), "command")
    command_aliases = _validate_aliases(aliases, command_name)
    try:
        hints = get_type_hints(callback, include_extras=True)
    except (NameError, TypeError, ValueError):
        hints = getattr(callback, "__annotations__", {})

    parameters: list[Parameter] = []
    context_parameter: inspect.Parameter | None = None
    option_flags: set[str] = set()
    for position, item in enumerate(signature.parameters.values()):
        if item.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
            raise CLIError(
                f"Command parameter {item.name!r} is variadic; declare each CLI parameter explicitly"
            )
        annotation = hints.get(item.name, item.annotation)
        if item.name == "ctx" or annotation is ExecutionContext:
            if context_parameter is not None:
                raise CLIError("A command may declare only one ExecutionContext parameter")
            context_parameter = item
            continue

        marker = item.default if isinstance(item.default, Parameter) else None
        if marker is None:
            kind = (
                ParameterKind.OPTION
                if item.kind is inspect.Parameter.KEYWORD_ONLY
                or item.default is not inspect.Parameter.empty
                else ParameterKind.ARGUMENT
            )
            spec = Parameter(kind=kind)
            declared_default = item.default
        else:
            spec = marker
            declared_default = marker.default
            if declared_default is MISSING and item.default is not marker:
                declared_default = item.default

        if item.name.startswith("_operandi_"):
            raise CLIError(f"Reserved command parameter name: {item.name!r}")
        candidate = replace(
            spec,
            name=item.name,
            annotation=annotation,
            default=declared_default,
            required=spec.required if spec.required is not None else declared_default is MISSING,
            python_kind=item.kind,
            position=position,
        )
        if candidate.kind is ParameterKind.OPTION:
            flags = candidate.flags or (f"--{item.name.replace('_', '-')}",)
            if any(flag in {"-h", "--help"} for flag in flags):
                raise CLIError("The -h/--help option is reserved for automatic help")
            candidate = replace(candidate, flags=flags)
            if candidate.is_boolean_flag and candidate.default is MISSING:
                default = any(flag.startswith("--no-") for flag in flags)
                required = candidate.required if candidate.required is not None else False
                candidate = replace(candidate, default=default, required=required)
            for flag in flags:
                if flag in option_flags:
                    raise CLIError(f"Duplicate option flag {flag!r} in command {command_name!r}")
                option_flags.add(flag)
        if candidate.nargs is None and _sequence_origin(annotation) is not None:
            candidate = replace(candidate, nargs="+")
        parameters.append(candidate)

    command_help = help if help is not None else _summary(doc)
    return Command(
        name=command_name,
        callback=callback,
        parameters=tuple(parameters),
        help=command_help,
        aliases=command_aliases,
        context_name=context_parameter.name if context_parameter else None,
        context_kind=context_parameter.kind if context_parameter else None,
        context_position=(
            list(signature.parameters).index(context_parameter.name)
            if context_parameter is not None
            else None
        ),
    )


def _command_target(target: Any) -> tuple[Callable[..., Any], inspect.Signature, str]:
    if inspect.isclass(target):
        method_name = "run" if callable(getattr(target, "run", None)) else "__call__"
        descriptor = next(
            (base.__dict__[method_name] for base in target.__mro__ if method_name in base.__dict__),
            None,
        )
        if descriptor is None:
            raise CLIError(f"Command class {target.__name__} must define run() or __call__()")
        if isinstance(descriptor, staticmethod | classmethod):
            callback = getattr(target, method_name)
            signature = inspect.signature(callback)
        elif inspect.isfunction(descriptor):
            original_signature = inspect.signature(descriptor)
            parameters = list(original_signature.parameters.values())
            if parameters and parameters[0].name in {"self", "cls"}:
                signature = original_signature.replace(parameters=parameters[1:])
            else:
                signature = original_signature

            def callback(*args: Any, **kwargs: Any) -> Any:
                instance = target()
                return getattr(instance, method_name)(*args, **kwargs)

            callback.__name__ = target.__name__
            callback.__doc__ = inspect.getdoc(descriptor) or inspect.getdoc(target)
            callback.__annotations__ = {
                key: value
                for key, value in getattr(descriptor, "__annotations__", {}).items()
                if key not in {"self", "cls"}
            }
            callback.__dict__["__signature__"] = signature
        else:
            raise CLIError(f"Command class {target.__name__}.{method_name} must be a method")
        return callback, signature, inspect.getdoc(target) or inspect.getdoc(callback) or ""

    if not callable(target):
        method = getattr(target, "run", None)
        if not callable(method):
            raise CLIError("A command target must be a function, callable object, or class")
        target = method
    try:
        signature = inspect.signature(target)
    except (TypeError, ValueError) as error:
        raise CLIError(f"Cannot inspect command signature: {error}") from error
    return target, signature, inspect.getdoc(target) or ""


def _target_name(target: Any) -> str:
    if inspect.isclass(target):
        return target.__name__.replace("_", "-").lower()
    target_name = getattr(target, "__name__", target.__class__.__name__)
    return str(target_name).replace("_", "-").lower()


def _validate_name(name: str, kind: str) -> str:
    normalized = name.strip()
    if not _NAME.fullmatch(normalized):
        raise CLIError(
            f"Invalid {kind} name {name!r}; use letters, digits, hyphens, or underscores"
        )
    return normalized


def _validate_aliases(aliases: tuple[str, ...], name: str) -> tuple[str, ...]:
    normalized = tuple(_validate_name(alias, "alias") for alias in aliases)
    if name in normalized or len(set(normalized)) != len(normalized):
        raise CLIError("Command names and aliases must be unique")
    return normalized


def _summary(doc: str) -> str:
    cleaned = textwrap.dedent(doc).strip()
    return cleaned.splitlines()[0].strip() if cleaned else ""
