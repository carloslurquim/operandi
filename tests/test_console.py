from __future__ import annotations

from io import StringIO

import pytest

import operandi


def test_status_messages_use_independent_standard_and_error_streams() -> None:
    output = StringIO()
    errors = StringIO()
    console = operandi.Console(output, error_file=errors, color=False, symbols=False)

    console.info("working")
    console.success("done")
    console.warning("careful")
    console.error("failed")

    assert output.getvalue().splitlines() == ["i working", "+ done"]
    assert errors.getvalue().splitlines() == ["! careful", "x failed"]


def test_theme_controls_symbols_and_colors() -> None:
    output = StringIO()
    theme = operandi.Theme(
        colors={"success": "<green>"},
        symbols={"success": "OK"},
    )
    console = operandi.Console(output, theme=theme, color=True, symbols=True)

    console.success("ready")

    assert output.getvalue() == "<green>OK ready\x1b[0m\n"


def test_table_renders_rows_and_rejects_mismatched_width() -> None:
    output = StringIO()
    console = operandi.Console(output, color=False, symbols=False)

    rendered = console.table(["Name", "State"], [["compile", "success"], ["test", "failed"]])

    assert "compile" in rendered
    assert "success" in rendered
    assert rendered == output.getvalue().rstrip("\n")
    with pytest.raises(ValueError):
        console.table(["one", "two"], [["only one"]])
    with pytest.raises(ValueError):
        console.table([], [])


def test_panel_handles_empty_content_and_titles() -> None:
    output = StringIO()
    console = operandi.Console(output, color=False, symbols=False)

    rendered = console.panel("", title="Status")

    assert rendered.startswith("+-")
    assert "Status" in rendered
    assert rendered.endswith("+")


def test_progress_indicator_updates_and_context_manager_finishes() -> None:
    output = StringIO()
    console = operandi.Console(output, color=False, symbols=False)

    with console.progress(3, label="Build", width=6) as progress:
        progress.advance()
        progress.update(2)

    lines = output.getvalue().splitlines()
    assert lines[0].startswith("Build [")
    assert "1/3" in lines[1]
    assert "2/3" in lines[2]
    assert "3/3" in lines[-1]
    with pytest.raises(ValueError):
        console.progress(-1)
    with pytest.raises(ValueError):
        console.progress(1, width=0)


def test_execution_engine_does_not_print() -> None:
    output = StringIO()
    console = operandi.Console(output, color=False, symbols=False)

    result = operandi.execute(lambda: "quiet")

    assert result.value == "quiet"
    assert output.getvalue() == ""
    console.success("separate")
    assert output.getvalue() == "+ separate\n"
