"""Application lifecycle and argparse integration."""

from __future__ import annotations

import argparse
import asyncio
import inspect
import logging
import os
import re
import shlex
import sys
import traceback
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Never, TextIO

from ..config import AppConfig
from ..console import Console
from ..console import console as default_console
from ..engine import ExecutionContext, ExecutionResult, ExecutionState, Task, execute, execute_async
from ..exceptions import CLIError, ParameterError
from .commands import Command, Group, _build_command
from .parameters import MISSING, Parameter, ParameterKind


class AppEventName(StrEnum):
    """Supported application lifecycle event names."""

    APP_STARTED = "app.started"
    COMMAND_STARTED = "command.started"
    COMMAND_COMPLETED = "command.completed"
    COMMAND_FAILED = "command.failed"
    APP_SHUTDOWN = "app.shutdown"


@dataclass(frozen=True, slots=True)
class AppEvent:
    """Lifecycle event passed to an application handler.

    Attributes:
        name: Event type.
        app: The application that emitted the event.
        context: Shared context for this app run.
        command: Selected command, when one applies.
        result: Command result, when execution has completed.
        error: Failure associated with the event, when present.
    """

    name: AppEventName
    app: App
    context: ExecutionContext
    command: Command | None = None
    result: ExecutionResult | None = None
    error: BaseException | None = None


class _ParseFailure(Exception):
    def __init__(self, message: str, parser: argparse.ArgumentParser) -> None:
        super().__init__(message)
        self.parser = parser


class _ParserExit(Exception):
    def __init__(self, status: int) -> None:
        super().__init__(status)
        self.status = status


class _ArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args: Any, output_stream: TextIO, **kwargs: Any) -> None:
        self._output_stream = output_stream
        super().__init__(*args, **kwargs)
        self._stdout = output_stream

    def _print_message(self, message: str, file: Any = None) -> None:
        if message:
            stream = self._output_stream if file is None or file is sys.stdout else file
            stream.write(message)

    def print_help(self, file: Any = None) -> None:
        super().print_help(self._output_stream if file is None else file)

    def print_usage(self, file: Any = None) -> None:
        super().print_usage(self._output_stream if file is None else file)

    def error(self, message: str) -> Never:
        raise _ParseFailure(message, self)

    def exit(self, status: int = 0, message: str | None = None) -> Never:
        if message:
            self._print_message(message)
        raise _ParserExit(status)


class App:
    """Register commands and run one selected command.

    Args:
        name: Program name, required unless ``config`` is supplied.
        description: Text shown in the top-level help.
        version: Value displayed by ``--version``; omit the flag when unset.
        env_prefix: Prefix used to derive parameter environment-variable names.
        config: Immutable settings, not combined with ``name``, ``description``, ``version`` or
            ``env_prefix`` arguments.
        console: Output and error streams used by the parser and app.
        logger: Logger used when reporting application failures.
        error_handler: Return an exit code for an error, or ``None`` for default handling.

    Raises:
        ValueError: If neither ``name`` nor ``config`` is given, or if ``config`` is combined with
            ``name``, ``description``, ``version`` or ``env_prefix``.
    """

    def __init__(
        self,
        name: str | None = None,
        *,
        description: str | None = None,
        version: str | None = None,
        env_prefix: str | None = None,
        config: AppConfig | None = None,
        console: Console | None = None,
        logger: logging.Logger | None = None,
        error_handler: Callable[[AppEvent], int | None] | None = None,
    ) -> None:
        if config is not None:
            if (
                name is not None
                or description is not None
                or version is not None
                or env_prefix is not None
            ):
                raise ValueError("Pass either config or individual application settings, not both")
            self.config = config
        else:
            if name is None:
                raise ValueError("An application name or AppConfig is required")
            self.config = AppConfig(
                name=name,
                description=description or "",
                version=version,
                env_prefix=env_prefix,
            )
        self.console = console or default_console
        self.logger = logger or logging.getLogger(f"operandi.app.{self.config.name}")
        self.error_handler = error_handler
        self._entries: list[Command | Group] = []
        self._handlers: dict[AppEventName, list[Callable[[AppEvent], Any]]] = {
            event: [] for event in AppEventName
        }

    @property
    def name(self) -> str:
        """Application name used in help output and environment names."""

        return self.config.name

    @property
    def entries(self) -> tuple[Command | Group, ...]:
        """Registered top-level commands and groups in declaration order."""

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
            help: Short help text, otherwise the first docstring line is used.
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
        """Create and register a group for nested commands.

        Args:
            name: CLI name of the group.
            help: Description shown in group help.
            aliases: Alternative names accepted by the parser.

        Returns:
            The registered group, which can register commands or child groups.

        Raises:
            CLIError: If the name or aliases conflict with existing entries.
        """

        group = Group(name, help=help, aliases=aliases)
        self._add_entry(group)
        return group

    def on(
        self,
        event: str | AppEventName,
        handler: Callable[[AppEvent], Any] | None = None,
    ) -> Any:
        """Register a lifecycle handler directly or as a decorator.

        Args:
            event: One of the values in ``AppEventName``.
            handler: Callback receiving an ``AppEvent``; omit it to decorate a function.

        Returns:
            The registered handler, or a decorator that returns it.

        Raises:
            TypeError: If ``handler`` is not callable.
            ValueError: If ``event`` is not a supported lifecycle event.
        """

        event_name = AppEventName(event)

        def register(callback: Callable[[AppEvent], Any]) -> Callable[[AppEvent], Any]:
            if not callable(callback):
                raise TypeError("Lifecycle handler must be callable")
            self._handlers[event_name].append(callback)
            return callback

        return register if handler is None else register(handler)

    def run(self, argv: Sequence[str] | None = None) -> int:
        """Parse and execute one command without calling ``sys.exit``.

        Args:
            argv: Argument tokens; ``None`` reads them from ``sys.argv``.

        Returns:
            ``0`` for success, help or configured version output; ``2`` for parse or parameter
            errors; ``130`` for an interrupt; and ``1`` for other failures unless ``error_handler``
            supplies a code.
        """

        context = self._new_context()
        parser: _ArgumentParser | None = None
        command: Command | None = None
        result: ExecutionResult | None = None
        exit_code = 0
        try:
            self._emit(AppEventName.APP_STARTED, context)
            parser = self._build_parser()
            try:
                namespace = parser.parse_args(list(argv) if argv is not None else None)
            except _ParserExit as parser_exit:
                exit_code = parser_exit.status
            except _ParseFailure as parse_error:
                parse_error.parser.print_usage(file=self.console.error_file)
                self.console.error(f"{parse_error.parser.prog}: {parse_error}")
                exit_code = 2
            else:
                command = getattr(namespace, "_operandi_command", None)
                if command is None:
                    display_parser = getattr(namespace, "_operandi_display_parser", parser)
                    display_parser.print_help()
                else:
                    values = self._validated_values(
                        command, namespace, getattr(namespace, "_operandi_path", ())
                    )
                    path = (*tuple(getattr(namespace, "_operandi_path", ())), command.name)
                    self._emit(AppEventName.COMMAND_STARTED, context, command=command)
                    result = execute(
                        Task(
                            name="/".join(path),
                            action=lambda: command.invoke(values, context),
                        ),
                        context=context,
                    )
                    if (
                        result.status is ExecutionState.SUCCESS
                        or result.status is ExecutionState.SKIPPED
                    ):
                        self._emit(
                            AppEventName.COMMAND_COMPLETED,
                            context,
                            command=command,
                            result=result,
                        )
                    elif result.status is ExecutionState.CANCELLED:
                        self._emit(
                            AppEventName.COMMAND_FAILED,
                            context,
                            command=command,
                            result=result,
                            error=result.error,
                        )
                        exit_code = 130
                    else:
                        self._emit(
                            AppEventName.COMMAND_FAILED,
                            context,
                            command=command,
                            result=result,
                            error=result.error,
                        )
                        exit_code = self._report_error(
                            result.error or RuntimeError("Command failed"), context, command
                        )
        except ParameterError as error:
            self.console.error(f"Invalid parameter: {error}")
            exit_code = 2
        except KeyboardInterrupt:
            context.cancel("Interrupted by user")
            self.console.warning("Interrupted")
            exit_code = 130
        except Exception as error:
            exit_code = self._report_error(error, context, command)
        finally:
            try:
                self._emit(
                    AppEventName.APP_SHUTDOWN,
                    context,
                    command=command,
                    result=result,
                )
            except Exception as error:
                if exit_code == 0:
                    exit_code = self._report_error(error, context, command)
                else:
                    self.logger.exception("Application shutdown handler failed")
        return exit_code

    async def run_async(self, argv: Sequence[str] | None = None) -> int:
        """Parse and execute one command, awaiting async commands and lifecycle handlers.

        Args:
            argv: Argument tokens; ``None`` reads them from ``sys.argv``.

        Returns:
            The same exit codes as :meth:`run`.

        Raises:
            asyncio.CancelledError: If this run or an awaited operation is cancelled.
        """

        context = self._new_context()
        parser: _ArgumentParser | None = None
        command: Command | None = None
        result: ExecutionResult | None = None
        exit_code = 0
        try:
            await self._emit_async(AppEventName.APP_STARTED, context)
            parser = self._build_parser()
            try:
                namespace = parser.parse_args(list(argv) if argv is not None else None)
            except _ParserExit as parser_exit:
                exit_code = parser_exit.status
            except _ParseFailure as parse_error:
                parse_error.parser.print_usage(file=self.console.error_file)
                self.console.error(f"{parse_error.parser.prog}: {parse_error}")
                exit_code = 2
            else:
                command = getattr(namespace, "_operandi_command", None)
                if command is None:
                    display_parser = getattr(namespace, "_operandi_display_parser", parser)
                    display_parser.print_help()
                else:
                    values = self._validated_values(
                        command, namespace, getattr(namespace, "_operandi_path", ())
                    )
                    path = (*tuple(getattr(namespace, "_operandi_path", ())), command.name)
                    await self._emit_async(AppEventName.COMMAND_STARTED, context, command=command)
                    result = await execute_async(
                        Task(
                            name="/".join(path),
                            action=lambda: command.invoke(values, context),
                        ),
                        context=context,
                    )
                    if result.status in (ExecutionState.SUCCESS, ExecutionState.SKIPPED):
                        await self._emit_async(
                            AppEventName.COMMAND_COMPLETED,
                            context,
                            command=command,
                            result=result,
                        )
                    elif result.status is ExecutionState.CANCELLED:
                        await self._emit_async(
                            AppEventName.COMMAND_FAILED,
                            context,
                            command=command,
                            result=result,
                            error=result.error,
                        )
                        exit_code = 130
                    else:
                        await self._emit_async(
                            AppEventName.COMMAND_FAILED,
                            context,
                            command=command,
                            result=result,
                            error=result.error,
                        )
                        exit_code = await self._report_error_async(
                            result.error or RuntimeError("Command failed"),
                            context,
                            command,
                        )
        except ParameterError as error:
            self.console.error(f"Invalid parameter: {error}")
            exit_code = 2
        except KeyboardInterrupt:
            context.cancel("Interrupted by user")
            self.console.warning("Interrupted")
            exit_code = 130
        except asyncio.CancelledError:
            context.cancel("Async application run was cancelled")
            raise
        except Exception as error:
            exit_code = await self._report_error_async(error, context, command)
        finally:
            try:
                await self._emit_async(
                    AppEventName.APP_SHUTDOWN,
                    context,
                    command=command,
                    result=result,
                )
            except asyncio.CancelledError:
                raise
            except Exception as error:
                if exit_code == 0:
                    exit_code = await self._report_error_async(error, context, command)
                else:
                    self.logger.exception("Application shutdown handler failed")
        return exit_code

    def completion_script(self, shell: str = "bash") -> str:
        """Build static completions for registered command names and option flags.

        Args:
            shell: Target shell. Only ``"bash"`` is supported.

        Returns:
            A Bash function and ``complete`` registration line.

        Raises:
            NotImplementedError: If ``shell`` is not Bash.
        """

        if shell != "bash":
            raise NotImplementedError("Only Bash completion generation is currently supported")
        prog = self.config.prog or self.config.name
        function_name = "_operandi_complete_" + re.sub(r"\W+", "_", prog).strip("_")
        mapping: dict[str, list[str]] = {"": ["--help"]}
        alias_paths: list[tuple[str, str]] = []
        if self.config.version is not None:
            mapping[""].append("--version")

        def walk(entries: tuple[Command | Group, ...], path: tuple[str, ...]) -> None:
            mapping[" ".join(path)] = ["--help"]
            if path == () and self.config.version is not None:
                mapping[""].append("--version")
            for entry in entries:
                if isinstance(entry, Group):
                    group_path = (*path, entry.name)
                    mapping.setdefault(" ".join(path), []).extend((entry.name, *entry.aliases))
                    for alias in entry.aliases:
                        alias_paths.append((" ".join(group_path), " ".join((*path, alias))))
                    walk(entry.entries, group_path)
                else:
                    command_path = (*path, entry.name)
                    mapping.setdefault(" ".join(path), []).extend((entry.name, *entry.aliases))
                    for alias in entry.aliases:
                        alias_paths.append((" ".join(command_path), " ".join((*path, alias))))
                    words = ["--help"]
                    for parameter in entry.parameters:
                        if parameter.kind is ParameterKind.OPTION:
                            words.extend(parameter.flags)
                    mapping[" ".join(command_path)] = words

        walk(tuple(self._entries), ())
        for canonical, alias in alias_paths:
            prefix = f"{canonical} "
            for path, words in tuple(mapping.items()):
                if path == canonical or path.startswith(prefix):
                    mapping[alias + path[len(canonical) :]] = list(words)
        cases = []
        for path, words in mapping.items():
            unique_words = list(dict.fromkeys(words))
            cases.append(f"    {shlex.quote(path)}) words={shlex.quote(' '.join(unique_words))} ;;")
        return "\n".join(
            [
                f"{function_name}() {{",
                '  local cur="${COMP_WORDS[COMP_CWORD]}" path="" words="" i word',
                "  for ((i=1; i<COMP_CWORD; i++)); do",
                '    word="${COMP_WORDS[i]}"',
                '    [[ "$word" == -* ]] && continue',
                '    case "$path:$word" in',
                *self._completion_path_cases(mapping),
                "    esac",
                "  done",
                '  case "$path" in',
                *cases,
                '    *) words="--help" ;;',
                "  esac",
                '  COMPREPLY=( $(compgen -W "$words" -- "$cur") )',
                "}",
                f"complete -F {function_name} {shlex.quote(prog)}",
                "",
            ]
        )

    def _completion_path_cases(self, mapping: dict[str, list[str]]) -> list[str]:
        lines = []
        for path in sorted(
            (key for key in mapping if key), key=lambda value: (value.count(" "), value)
        ):
            if " " not in path:
                parent, name = "", path
            else:
                parent, name = path.rsplit(" ", 1)
            lines.append(f"      {shlex.quote(parent + ':' + name)}) path={shlex.quote(path)} ;;")
        lines.append("      *) ;;")
        return lines

    def _add_entry(self, entry: Command | Group) -> None:
        names = {entry.name, *entry.aliases}
        existing = {item.name for item in self._entries}
        existing.update(alias for item in self._entries for alias in item.aliases)
        duplicate = names & existing
        if duplicate:
            raise CLIError(f"Duplicate command or group name: {', '.join(sorted(duplicate))}")
        self._entries.append(entry)

    def _new_context(self) -> ExecutionContext:
        return ExecutionContext(data={"app": self.config.name}, logger=self.logger)

    def _build_parser(self) -> _ArgumentParser:
        output_stream = self.console.file

        class AppArgumentParser(_ArgumentParser):
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                super().__init__(*args, output_stream=output_stream, **kwargs)

        parser = AppArgumentParser(
            prog=self.config.prog or self.config.name,
            description=self.config.description or None,
            allow_abbrev=False,
            formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        )
        parser.set_defaults(_operandi_display_parser=parser)
        if self.config.version is not None:
            parser.add_argument(
                "--version",
                action="version",
                version=f"%(prog)s {self.config.version}",
                help="Show version and exit",
            )
        self._add_entries(parser, tuple(self._entries), path=())
        return parser

    def _add_entries(
        self,
        parser: _ArgumentParser,
        entries: tuple[Command | Group, ...],
        *,
        path: tuple[str, ...],
    ) -> None:
        if not entries:
            return
        subparsers = parser.add_subparsers(
            title="commands" if not path else "subcommands",
            dest="_operandi_selected",
            parser_class=type(parser),
        )
        for entry in entries:
            child_path = (*path, entry.name)
            kwargs: dict[str, Any] = {
                "help": entry.help or None,
                "aliases": list(entry.aliases),
                "allow_abbrev": False,
                "formatter_class": argparse.ArgumentDefaultsHelpFormatter,
            }
            if isinstance(entry, Group):
                kwargs["description"] = entry.help or None
            child_parser = subparsers.add_parser(entry.name, **kwargs)
            if isinstance(entry, Group):
                child_parser.set_defaults(
                    _operandi_group=entry,
                    _operandi_path=child_path,
                    _operandi_display_parser=child_parser,
                )
                self._add_entries(child_parser, entry.entries, path=child_path)
            else:
                child_parser.set_defaults(
                    _operandi_command=entry,
                    _operandi_path=path,
                )
                self._add_parameters(child_parser, entry, path)

    def _add_parameters(
        self,
        parser: _ArgumentParser,
        command: Command,
        path: tuple[str, ...],
    ) -> None:
        for parameter in command.parameters:
            if parameter.name.startswith("_operandi_"):
                raise CLIError(f"Reserved command parameter name: {parameter.name!r}")
            env_name = parameter.env or self._environment_name(path, command.name, parameter.name)
            env_value: Any = MISSING
            if env_name is not None and env_name in os.environ:
                try:
                    env_value = parameter.convert(os.environ[env_name])
                except (TypeError, ValueError) as error:
                    raise ParameterError(f"{env_name}: {error}") from error

            default = env_value if env_value is not MISSING else parameter.default
            if parameter.is_boolean_flag and default is MISSING:
                default = _negative_flag(parameter) or False
            if default is MISSING and parameter.required is False:
                default = None
            effective = parameter
            if env_name is not None:
                effective = Parameter(
                    kind=parameter.kind,
                    name=parameter.name,
                    flags=parameter.flags,
                    default=default,
                    help=parameter.help,
                    annotation=parameter.annotation,
                    converter=parameter.converter,
                    choices=parameter.choices,
                    env=env_name,
                    required=parameter.required,
                    validator=parameter.validator,
                    nargs=parameter.nargs,
                    metavar=parameter.metavar,
                    is_flag=parameter.is_flag,
                    python_kind=parameter.python_kind,
                    position=parameter.position,
                )
            required = (
                parameter.required
                if parameter.required is not None
                else parameter.default is MISSING
            )
            if (
                parameter.is_boolean_flag
                and parameter.default is MISSING
                and parameter.required is None
            ):
                required = False
            required_for_parser = required and env_name is None

            help_text = parameter.help or ""
            if env_name:
                help_text = f"{help_text} [env: {env_name}]".strip()
            kwargs: dict[str, Any] = {
                "help": help_text or None,
            }
            if parameter.metavar:
                kwargs["metavar"] = parameter.metavar
            if default is not MISSING:
                kwargs["default"] = default
            if parameter.choices is not None:
                kwargs["choices"] = parameter.choices

            if parameter.kind is ParameterKind.ARGUMENT:
                nargs = parameter.nargs
                if nargs is None and (not required or env_name is not None):
                    nargs = "?"
                if nargs is not None:
                    kwargs["nargs"] = nargs
                if not parameter.is_boolean_flag:
                    kwargs["type"] = effective.convert
                if parameter.metavar:
                    kwargs["metavar"] = parameter.metavar
                parser.add_argument(parameter.name, **kwargs)
            else:
                flags = parameter.flags or (f"--{parameter.name.replace('_', '-')}",)
                kwargs["dest"] = parameter.name
                if any(flag in {"-h", "--help"} for flag in flags):
                    raise CLIError("The -h/--help option is reserved for automatic help")
                if parameter.is_boolean_flag:
                    if parameter.nargs is not None:
                        raise CLIError(f"Boolean flag {flags[0]!r} cannot use nargs")
                    kwargs["action"] = "store_false" if default is True else "store_true"
                else:
                    kwargs["type"] = effective.convert
                    if parameter.nargs is not None:
                        kwargs["nargs"] = parameter.nargs
                kwargs["required"] = required_for_parser
                parser.add_argument(*flags, **kwargs)

    def _environment_name(
        self,
        path: tuple[str, ...],
        command_name: str,
        parameter_name: str,
    ) -> str | None:
        if self.config.env_prefix is None:
            return None
        parts = (self.config.env_prefix, *path, command_name, parameter_name)
        normalized = [re.sub(r"[^A-Za-z0-9]+", "_", part).strip("_").upper() for part in parts]
        return "_".join(part for part in normalized if part)

    def _validated_values(
        self,
        command: Command,
        namespace: argparse.Namespace,
        path: tuple[str, ...],
    ) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for parameter in command.parameters:
            value = getattr(namespace, parameter.name, None)
            try:
                values[parameter.name] = parameter.validate(value)
            except ParameterError as error:
                env_name = parameter.env or self._environment_name(
                    path, command.name, parameter.name
                )
                if env_name and " or set " not in str(error):
                    raise ParameterError(f"{error} (or set {env_name})") from error
                raise
        return values

    def _emit(
        self,
        event_name: AppEventName,
        context: ExecutionContext,
        *,
        command: Command | None = None,
        result: ExecutionResult | None = None,
        error: BaseException | None = None,
    ) -> None:
        event = AppEvent(event_name, self, context, command, result, error)
        for handler in tuple(self._handlers[event_name]):
            returned = handler(event)
            if inspect.isawaitable(returned):
                close = getattr(returned, "close", None)
                if callable(close):
                    close()
                raise TypeError("Async lifecycle handlers require app.run_async()")

    async def _emit_async(
        self,
        event_name: AppEventName,
        context: ExecutionContext,
        *,
        command: Command | None = None,
        result: ExecutionResult | None = None,
        error: BaseException | None = None,
    ) -> None:
        event = AppEvent(event_name, self, context, command, result, error)
        for handler in tuple(self._handlers[event_name]):
            returned = handler(event)
            if inspect.isawaitable(returned):
                await returned

    def _report_error(
        self,
        error: BaseException,
        context: ExecutionContext,
        command: Command | None,
    ) -> int:
        event = AppEvent(AppEventName.COMMAND_FAILED, self, context, command, error=error)
        if self.error_handler is not None:
            status = self.error_handler(event)
            if status is not None:
                return status
        if self.logger.hasHandlers():
            self.logger.error(
                "Operandi application failed",
                exc_info=(type(error), error, error.__traceback__),
            )
        self.console.error(f"{type(error).__name__}: {error}")
        if self.config.show_tracebacks:
            traceback.print_exception(
                type(error), error, error.__traceback__, file=self.console.error_file
            )
        return 1

    async def _report_error_async(
        self,
        error: BaseException,
        context: ExecutionContext,
        command: Command | None,
    ) -> int:
        event = AppEvent(AppEventName.COMMAND_FAILED, self, context, command, error=error)
        if self.error_handler is not None:
            status = self.error_handler(event)
            if inspect.isawaitable(status):
                status = await status
            if status is not None:
                return status
        if self.logger.hasHandlers():
            self.logger.error(
                "Operandi application failed",
                exc_info=(type(error), error, error.__traceback__),
            )
        self.console.error(f"{type(error).__name__}: {error}")
        if self.config.show_tracebacks:
            traceback.print_exception(
                type(error), error, error.__traceback__, file=self.console.error_file
            )
        return 1


def _negative_flag(parameter: Parameter) -> bool:
    return any(flag.startswith("--no-") for flag in parameter.flags)
