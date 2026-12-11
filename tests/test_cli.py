from __future__ import annotations

import asyncio
from io import StringIO

import pytest

import operandi

_COLLECTION_OPTION = operandi.Option("--extra", nargs="+", default=None)
_RESERVED_HELP_OPTION = operandi.Option("--help", default=False)


def make_app(
    name: str = "demo",
    *,
    env_prefix: str | None = None,
    version: str | None = None,
    error_handler=None,
):
    output = StringIO()
    errors = StringIO()
    output_console = operandi.Console(
        output,
        error_file=errors,
        color=False,
        symbols=False,
    )
    app = operandi.App(
        name,
        description="A test application",
        env_prefix=env_prefix,
        version=version,
        console=output_console,
        error_handler=error_handler,
    )
    return app, output, errors


def test_application_initialization_and_config() -> None:
    app, _, _ = make_app()
    assert app.name == "demo"

    configured = operandi.App(config=operandi.AppConfig("configured", version="2"))
    assert configured.name == "configured"

    with pytest.raises(ValueError):
        operandi.App()
    with pytest.raises(ValueError):
        operandi.App("both", config=operandi.AppConfig("configured"))
    with pytest.raises(ValueError):
        operandi.AppConfig("")


def test_decorator_command_converts_arguments_and_options() -> None:
    app, _, _ = make_app()
    calls: list[tuple[str, int, bool]] = []

    @app.command()
    def greet(
        name: str, count: int = 2, *, excited: bool = operandi.Option("--excited", default=False)
    ) -> None:
        calls.append((name, count, excited))

    assert app.run(["greet", "Ada", "--count", "3", "--excited"]) == 0
    assert calls == [("Ada", 3, True)]
    assert app.run(["greet", "Lin"]) == 0
    assert calls[-1] == ("Lin", 2, False)


def test_collection_annotations_are_converted_to_the_declared_shape() -> None:
    app, _, _ = make_app()
    calls: list[tuple[tuple[int, ...], list[int] | None]] = []

    @app.command()
    def collect(
        values: tuple[int, ...],
        *,
        extra: list[int] | None = _COLLECTION_OPTION,
    ) -> None:
        calls.append((values, extra))

    assert app.run(["collect", "1", "2", "--extra", "3", "4"]) == 0
    assert calls == [((1, 2), [3, 4])]
    assert app.run(["collect", "5"]) == 0
    assert calls[-1] == ((5,), None)


def test_command_argument_conversion_and_validation() -> None:
    app, _, errors = make_app()
    values: list[int] = []

    @app.command()
    def count(
        value: int = operandi.Argument(
            validator=lambda item: "must be positive" if item < 1 else None
        ),
    ) -> None:
        values.append(value)

    assert app.run(["count", "4"]) == 0
    assert values == [4]
    assert app.run(["count", "0"]) == 2
    assert "must be positive" in errors.getvalue()
    assert app.run(["count", "not-a-number"]) == 2
    assert "invalid" in errors.getvalue().lower()


def test_choices_and_required_options_produce_useful_errors() -> None:
    app, _, errors = make_app()

    @app.command()
    def deploy(*, region: str = operandi.Option("--region", choices=("eu", "us"))) -> None:
        return None

    assert app.run(["deploy"]) == 2
    assert "--region" in errors.getvalue()
    assert app.run(["deploy", "--region", "apac"]) == 2
    assert "invalid choice" in errors.getvalue()


def test_help_version_and_missing_command() -> None:
    app, output, _ = make_app(version="3.2.1")

    @app.command()
    def hello(name: str) -> None:
        return None

    assert app.run(["--help"]) == 0
    assert "usage: demo" in output.getvalue()
    assert "hello" in output.getvalue()
    output.seek(0)
    output.truncate()

    assert app.run(["--version"]) == 0
    assert "demo 3.2.1" in output.getvalue()
    output.seek(0)
    output.truncate()

    assert app.run([]) == 0
    assert "usage: demo" in output.getvalue()


def test_parse_errors_return_two_and_write_to_error_stream() -> None:
    app, _, errors = make_app()

    @app.command()
    def hello(name: str) -> None:
        return None

    assert app.run(["hello", "--unknown"]) == 2
    assert "unrecognized arguments" in errors.getvalue()
    assert "usage:" in errors.getvalue()


def test_environment_defaults_support_arguments_and_options(monkeypatch) -> None:
    app, _, _ = make_app(env_prefix="MY_APP")
    calls: list[tuple[str, int]] = []

    @app.command()
    def start(name: str, port: int = operandi.Option("--port", default=8080)) -> None:
        calls.append((name, port))

    monkeypatch.setenv("MY_APP_START_NAME", "from-env")
    monkeypatch.setenv("MY_APP_START_PORT", "9090")
    assert app.run(["start"]) == 0
    assert calls == [("from-env", 9090)]
    assert app.run(["start", "cli-name", "--port", "7070"]) == 0
    assert calls[-1] == ("cli-name", 7070)


def test_explicit_environment_name_and_help_annotation(monkeypatch) -> None:
    app, output, _ = make_app()
    calls: list[int] = []

    @app.command()
    def serve(port: int = operandi.Option("--port", default=8000, env="SERVICE_PORT")) -> None:
        calls.append(port)

    monkeypatch.setenv("SERVICE_PORT", "8443")
    assert app.run(["serve"]) == 0
    assert calls == [8443]
    assert app.run(["serve", "--help"]) == 0
    assert "SERVICE_PORT" in output.getvalue()


def test_nested_groups_and_aliases() -> None:
    app, _, _ = make_app()
    calls: list[str] = []
    database = app.group("database", help="Database commands", aliases=("db",))
    maintenance = database.group("maintenance")

    @maintenance.command(name="vacuum", aliases=("clean",))
    def vacuum() -> None:
        calls.append("vacuum")

    assert app.run(["db", "maintenance", "clean"]) == 0
    assert calls == ["vacuum"]
    assert app.run(["database", "maintenance", "vacuum", "--help"]) == 0


def test_class_based_command_uses_same_parameter_model() -> None:
    app, _, _ = make_app()
    calls: list[str] = []

    class Welcome:
        """Welcome a user."""

        def run(self, name: str = operandi.Argument(help="Name to welcome")) -> None:
            calls.append(name)

    app.command(Welcome)
    assert app.run(["welcome", "Grace"]) == 0
    assert calls == ["Grace"]


def test_command_context_injection_and_lifecycle_hooks() -> None:
    app, _, _ = make_app()
    calls: list[str] = []
    events: list[str] = []

    @app.on("app.started")
    def started(event: operandi.AppEvent) -> None:
        events.append(event.name.value)

    @app.on("command.completed")
    def completed(event: operandi.AppEvent) -> None:
        events.append(event.name.value)
        assert event.result is not None

    @app.on("app.shutdown")
    def shutdown(event: operandi.AppEvent) -> None:
        events.append(event.name.value)

    @app.command()
    def run(ctx: operandi.ExecutionContext, value: int) -> None:
        calls.append(f"{ctx.data['app']}:{value}")

    assert app.run(["run", "5"]) == 0
    assert calls == ["demo:5"]
    assert events == ["app.started", "command.completed", "app.shutdown"]


def test_async_application_and_async_hooks() -> None:
    app, _, _ = make_app()
    calls: list[str] = []

    @app.on("app.started")
    async def started(event: operandi.AppEvent) -> None:
        calls.append(event.name.value)

    @app.command()
    async def hello(name: str) -> str:
        calls.append(name)
        return name.upper()

    assert asyncio.run(app.run_async(["hello", "Ada"])) == 0
    assert calls == ["app.started", "Ada"]


def test_completion_script_has_commands_groups_and_options() -> None:
    app, _, _ = make_app(version="1.0")

    @app.command()
    def hello(*, verbose: bool = operandi.Option("-v", "--verbose", default=False)) -> None:
        return None

    group = app.group("db", aliases=("database",))
    group.command(lambda: None, name="migrate", aliases=("up",))

    script = app.completion_script()
    assert "complete -F _operandi_complete_demo demo" in script
    assert "--verbose" in script
    assert "migrate" in script
    assert "database" in script
    assert "up" in script
    assert "--version" in script
    with pytest.raises(NotImplementedError):
        app.completion_script("fish")


def test_lifecycle_error_handler_can_choose_exit_code() -> None:
    seen = []

    def handle(event: operandi.AppEvent) -> int:
        seen.append((event.name.value, type(event.error).__name__))
        return 23

    app, _, _ = make_app(error_handler=handle)

    @app.command()
    def fail() -> None:
        raise RuntimeError("failed")

    assert app.run(["fail"]) == 23
    assert seen == [("command.failed", "RuntimeError")]


def test_duplicate_registration_is_rejected() -> None:
    app, _, _ = make_app()

    @app.command()
    def one() -> None:
        return None

    with pytest.raises(operandi.CLIError):
        app.command(lambda: None, name="one")


def test_help_parameter_name_is_allowed_but_reserved_flags_are_not() -> None:
    app, _, _ = make_app()
    seen: list[str] = []

    @app.command()
    def explain(help: str) -> None:
        seen.append(help)

    assert app.run(["explain", "details"]) == 0
    assert seen == ["details"]

    with pytest.raises(operandi.CLIError):

        def bad_option(*, details: bool = _RESERVED_HELP_OPTION) -> None:
            return None

        app.command(bad_option, name="bad-option")

    with pytest.raises(operandi.CLIError):
        app.command(lambda _operandi_internal: None, name="bad-name")


def test_prompt_confirm_and_choose_helpers() -> None:
    prompts = iter(["bad", "5"])
    output = StringIO()
    value = operandi.prompt(
        "Count",
        type=int,
        validator=lambda item: "must be at least 1" if item < 1 else None,
        input_fn=lambda message: next(prompts),
        output=output,
        max_attempts=2,
    )
    assert value == 5
    assert "Invalid value" in output.getvalue()
    assert operandi.prompt("Count", default="6", type=int, input_fn=lambda message: "") == 6
    assert operandi.prompt("Name", default=7, type=str, input_fn=lambda message: "") == "7"

    answers = iter(["", "no"])
    assert operandi.confirm("Continue?", default=True, input_fn=lambda message: next(answers))
    assert not operandi.confirm("Continue?", input_fn=lambda message: "no")

    selected = operandi.choose(
        "Pick",
        ["alpha", "beta"],
        input_fn=lambda message: "2",
        output=output,
    )
    assert selected == "beta"

    with pytest.raises(operandi.PromptError):
        operandi.prompt("Needed", type=int, input_fn=lambda message: "", max_attempts=1)
