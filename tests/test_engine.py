from __future__ import annotations

import asyncio
import time

import pytest

import operandi


def test_execute_function_returns_structured_result_and_injects_context() -> None:
    context = operandi.ExecutionContext()

    def operation(ctx: operandi.ExecutionContext, value: int) -> int:
        ctx.data["seen"] = value
        return value * 2

    result = operandi.execute(operation, 4, context=context)

    assert result.status is operandi.ExecutionState.SUCCESS
    assert result.value == 8
    assert result.attempts == 1
    assert result.state_history == (
        operandi.ExecutionState.PENDING,
        operandi.ExecutionState.RUNNING,
        operandi.ExecutionState.SUCCESS,
    )
    assert context.data["seen"] == 4
    assert result.ok


def test_execute_captures_failure_and_sync_api_rejects_awaitables() -> None:
    def broken() -> None:
        raise ValueError("broken")

    failure = operandi.execute(broken)
    assert failure.status is operandi.ExecutionState.FAILED
    assert isinstance(failure.error, ValueError)
    assert str(failure.error) == "broken"

    async def async_action() -> None:
        return None

    sync_async = operandi.execute(async_action)
    assert sync_async.status is operandi.ExecutionState.FAILED
    assert isinstance(sync_async.error, operandi.AsyncOperationError)


def test_task_retries_then_succeeds_and_emits_retry_event() -> None:
    attempts = 0
    events: list[str] = []
    context = operandi.ExecutionContext()
    context.listen(lambda event: events.append(event.event))

    def flaky() -> str:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise ValueError("try again")
        return "complete"

    task = operandi.Task(
        "flaky",
        flaky,
        retry=operandi.RetryPolicy(max_attempts=2),
    )
    result = operandi.execute(task, context=context)

    assert result.status is operandi.ExecutionState.SUCCESS
    assert result.value == "complete"
    assert result.attempts == 2
    assert operandi.ExecutionState.RETRYING in result.state_history
    assert events.count("retrying") == 1


def test_task_does_not_retry_unlisted_exception() -> None:
    attempts = 0

    def flaky() -> None:
        nonlocal attempts
        attempts += 1
        raise TypeError("not retriable")

    task = operandi.Task(
        "flaky",
        flaky,
        retry=operandi.RetryPolicy(max_attempts=4, exceptions=(ValueError,)),
    )
    result = operandi.execute(task)

    assert result.status is operandi.ExecutionState.FAILED
    assert result.attempts == 1
    assert attempts == 1
    assert isinstance(result.error, TypeError)


def test_workflow_runs_sequentially_and_shares_context_results() -> None:
    context = operandi.ExecutionContext()
    order: list[str] = []

    def compile_project(ctx: operandi.ExecutionContext) -> str:
        order.append("compile")
        ctx.data["artifact"] = "build/app"
        return "build/app"

    def run_tests(ctx: operandi.ExecutionContext) -> str:
        order.append("test")
        assert ctx.value("compile-project") == "build/app"
        return "passed"

    workflow = operandi.Workflow("build", [compile_project, run_tests])
    result = operandi.execute(workflow, context=context)

    assert result.status is operandi.ExecutionState.SUCCESS
    assert order == ["compile", "test"]
    assert result.value == {"compile-project": "build/app", "run-tests": "passed"}
    assert [child.status for child in result.children] == [
        operandi.ExecutionState.SUCCESS,
        operandi.ExecutionState.SUCCESS,
    ]
    assert context.data["artifact"] == "build/app"


def test_workflow_stop_and_continue_policies() -> None:
    called: list[str] = []

    def failure() -> None:
        called.append("failure")
        raise RuntimeError("no")

    def tail() -> None:
        called.append("tail")

    stopped = operandi.execute(
        operandi.Workflow("stop", [failure, tail], error_policy=operandi.ErrorPolicy.STOP)
    )
    assert stopped.status is operandi.ExecutionState.FAILED
    assert stopped.children[1].status is operandi.ExecutionState.SKIPPED
    assert called == ["failure"]

    called.clear()
    continued = operandi.execute(
        operandi.Workflow("continue", [failure, tail], error_policy=operandi.ErrorPolicy.CONTINUE)
    )
    assert continued.status is operandi.ExecutionState.FAILED
    assert continued.children[1].status is operandi.ExecutionState.SUCCESS
    assert called == ["failure", "tail"]


def test_nested_workflow_and_condition_skipping() -> None:
    calls: list[str] = []
    inner = operandi.Workflow("inner", [lambda: calls.append("inner")])
    outer = operandi.Workflow(
        "outer",
        [inner, operandi.Task("skip", lambda: calls.append("skip"), condition=False)],
    )

    result = operandi.execute(outer)

    assert result.status is operandi.ExecutionState.SUCCESS
    assert result.children[0].status is operandi.ExecutionState.SUCCESS
    assert result.children[1].status is operandi.ExecutionState.SKIPPED
    assert calls == ["inner"]


def test_dry_run_requires_explicit_behavior() -> None:
    calls: list[str] = []
    ordinary = operandi.Task("ordinary", lambda: calls.append("ordinary"))
    preview = operandi.Task(
        "preview",
        lambda: calls.append("real-preview-action"),
        dry_run=lambda ctx: calls.append(f"preview:{ctx.dry_run}") or "planned",
    )

    result = operandi.execute(
        operandi.Workflow("plan", [ordinary, preview]),
        dry_run=True,
    )

    assert result.status is operandi.ExecutionState.SUCCESS
    assert result.children[0].status is operandi.ExecutionState.SKIPPED
    assert result.children[0].skipped_reason == "No dry-run behavior was declared"
    assert result.children[1].value == "planned"
    assert calls == ["preview:True"]


def test_cancellation_is_cooperative_and_marks_remaining_work_cancelled() -> None:
    context = operandi.ExecutionContext()
    calls: list[str] = []

    def cancel(ctx: operandi.ExecutionContext) -> None:
        calls.append("cancel")
        ctx.cancel("stop requested")

    workflow = operandi.Workflow("cancelled", [cancel, lambda: calls.append("later")])
    result = operandi.execute(workflow, context=context)

    assert result.status is operandi.ExecutionState.CANCELLED
    assert result.children[0].status is operandi.ExecutionState.CANCELLED
    assert result.children[1].status is operandi.ExecutionState.CANCELLED
    assert calls == ["cancel"]


def test_pre_cancelled_task_does_not_run() -> None:
    context = operandi.ExecutionContext()
    context.cancel("before start")
    called = False

    def action() -> None:
        nonlocal called
        called = True

    result = operandi.execute(action, context=context)
    assert result.status is operandi.ExecutionState.CANCELLED
    assert result.state_history[-1] is operandi.ExecutionState.CANCELLED
    assert not called


def test_sync_timeout_is_reported_after_cooperative_call_returns() -> None:
    task = operandi.Task("slow", lambda: time.sleep(0.02), timeout=0.005)
    result = operandi.execute(task)

    assert result.status is operandi.ExecutionState.FAILED
    assert isinstance(result.error, operandi.ExecutionTimeout)


def test_async_execution_supports_success_timeout_and_cancellation() -> None:
    async def scenario() -> None:
        async def fetch(ctx: operandi.ExecutionContext) -> int:
            await asyncio.sleep(0.001)
            return 7

        successful = await operandi.execute_async(operandi.Task("fetch", fetch, timeout=0.2))
        assert successful.status is operandi.ExecutionState.SUCCESS
        assert successful.value == 7

        async def hang() -> None:
            await asyncio.sleep(1)

        timed_out = await operandi.execute_async(operandi.Task("timeout", hang, timeout=0.005))
        assert timed_out.status is operandi.ExecutionState.FAILED
        assert isinstance(timed_out.error, operandi.ExecutionTimeout)

        context = operandi.ExecutionContext()

        async def cancel(ctx: operandi.ExecutionContext) -> None:
            ctx.cancel("async stop")

        cancelled = await operandi.execute_async(
            operandi.Workflow("async-cancel", [cancel, hang]),
            context=context,
        )
        assert cancelled.status is operandi.ExecutionState.CANCELLED
        assert cancelled.children[1].status is operandi.ExecutionState.CANCELLED

    asyncio.run(scenario())


def test_async_retry_and_workflow_results() -> None:
    async def scenario() -> None:
        attempts = 0

        async def flaky() -> str:
            nonlocal attempts
            attempts += 1
            if attempts < 2:
                raise ValueError("retry")
            return "done"

        result = await operandi.execute_async(
            operandi.Workflow(
                "root",
                [operandi.Task("async-task", flaky, retry=operandi.RetryPolicy(max_attempts=2))],
            )
        )
        assert result.status is operandi.ExecutionState.SUCCESS
        assert result.children[0].attempts == 2
        assert result.children[0].value == "done"

    asyncio.run(scenario())


def test_execution_context_listeners_are_isolated_from_work() -> None:
    context = operandi.ExecutionContext()
    seen: list[str] = []
    remove = context.listen(lambda event: seen.append(event.event))
    context.listen(lambda event: (_ for _ in ()).throw(RuntimeError("listener")))

    result = operandi.execute(lambda: "ok", context=context)
    remove()

    assert result.status is operandi.ExecutionState.SUCCESS
    assert "operation_started" in seen
    assert "operation_finished" in seen


def test_policy_validation() -> None:
    with pytest.raises(ValueError):
        operandi.RetryPolicy(max_attempts=0)
    with pytest.raises(ValueError):
        operandi.Task("bad", lambda: None, timeout=0)
