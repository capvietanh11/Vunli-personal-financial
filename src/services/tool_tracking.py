import time
from typing import Any
from uuid import UUID

from langchain_core.callbacks import AsyncCallbackHandler


class ToolCallTracker(AsyncCallbackHandler):
    """Records real per-tool-call latency and success/failure for one agent turn, via
    LangChain's callback hooks — not guessed from ToolMessage content, which can't tell
    a genuine error apart from a tool that legitimately returns the word 'error' in its
    text. Attach one fresh instance per request via config={"callbacks": [tracker]}."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self._starts: dict[UUID, tuple[str, float]] = {}

    async def on_tool_start(
        self, serialized: dict[str, Any], input_str: str, *, run_id: UUID, **kwargs: Any
    ) -> None:
        name = serialized.get("name", "unknown_tool")
        self._starts[run_id] = (name, time.perf_counter())

    async def on_tool_end(self, output: Any, *, run_id: UUID, **kwargs: Any) -> None:
        self._finish(run_id, success=True, error=None)

    async def on_tool_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        self._finish(run_id, success=False, error=str(error))

    def _finish(self, run_id: UUID, success: bool, error: str | None) -> None:
        started = self._starts.pop(run_id, None)
        if started is None:
            return
        name, start_time = started
        duration_ms = int((time.perf_counter() - start_time) * 1000)
        self.calls.append({"name": name, "duration_ms": duration_ms, "success": success, "error": error})
