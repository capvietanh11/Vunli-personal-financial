from uuid import uuid4

import pytest

from src.services.tool_tracking import ToolCallTracker


@pytest.mark.asyncio
async def test_tracks_successful_tool_call():
    tracker = ToolCallTracker()
    run_id = uuid4()
    await tracker.on_tool_start({"name": "get_spending_summary"}, "{}", run_id=run_id)
    await tracker.on_tool_end("some result", run_id=run_id)

    assert len(tracker.calls) == 1
    call = tracker.calls[0]
    assert call["name"] == "get_spending_summary"
    assert call["success"] is True
    assert call["error"] is None
    assert call["duration_ms"] >= 0


@pytest.mark.asyncio
async def test_tracks_failed_tool_call():
    tracker = ToolCallTracker()
    run_id = uuid4()
    await tracker.on_tool_start({"name": "propose_create_transaction"}, "{}", run_id=run_id)
    await tracker.on_tool_error(RuntimeError("db locked"), run_id=run_id)

    assert len(tracker.calls) == 1
    call = tracker.calls[0]
    assert call["name"] == "propose_create_transaction"
    assert call["success"] is False
    assert call["error"] == "db locked"


@pytest.mark.asyncio
async def test_tracks_multiple_calls_independently():
    tracker = ToolCallTracker()
    run_id_1, run_id_2 = uuid4(), uuid4()
    await tracker.on_tool_start({"name": "tool_a"}, "{}", run_id=run_id_1)
    await tracker.on_tool_start({"name": "tool_b"}, "{}", run_id=run_id_2)
    await tracker.on_tool_end("ok", run_id=run_id_2)
    await tracker.on_tool_error(ValueError("bad"), run_id=run_id_1)

    names_and_success = {(c["name"], c["success"]) for c in tracker.calls}
    assert names_and_success == {("tool_a", False), ("tool_b", True)}


@pytest.mark.asyncio
async def test_end_without_matching_start_is_ignored():
    tracker = ToolCallTracker()
    await tracker.on_tool_end("orphan", run_id=uuid4())
    assert tracker.calls == []


@pytest.mark.asyncio
async def test_missing_name_falls_back_to_unknown_tool():
    tracker = ToolCallTracker()
    run_id = uuid4()
    await tracker.on_tool_start({}, "{}", run_id=run_id)
    await tracker.on_tool_end("ok", run_id=run_id)
    assert tracker.calls[0]["name"] == "unknown_tool"
