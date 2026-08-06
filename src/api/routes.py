import re
import time

from fastapi import APIRouter, Depends, HTTPException
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.graph import get_agent
from src.config import get_settings
from src.db.base import get_db
from src.db.models import AgentLog, AgentStatus, User
from src.models.schemas import ChatRequest, ChatResponse
from src.services.auth import get_current_user

router = APIRouter()


def _extract_text(content: str | list) -> str:
    """Gemini (and other multimodal-capable models) may return content as a list of
    typed parts (e.g. [{"type": "text", "text": "..."}]) instead of a plain string."""
    if isinstance(content, str):
        return content
    parts = []
    for part in content:
        if isinstance(part, str):
            parts.append(part)
        elif isinstance(part, dict) and part.get("type") == "text":
            parts.append(part.get("text", ""))
    return "".join(parts)


def _extract_proposal_ids(tool_trace: list[str]) -> list[int]:
    """propose_* tools embed 'đề xuất #<id>' in their return text — pull those ids out
    so the frontend knows a new pending HITL proposal exists without a separate query."""
    ids = []
    for line in tool_trace:
        for match in re.finditer(r"đề xuất #(\d+)", line):
            ids.append(int(match.group(1)))
    return ids


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
) -> ChatResponse:
    """Chat với AI agent, có quyền truy cập dữ liệu tài chính thật của người dùng."""
    settings = get_settings()
    uid = user.id
    started = time.perf_counter()

    try:
        agent = get_agent(uid)
        result = await agent.ainvoke({"messages": [HumanMessage(content=request.message)]})
        messages = result["messages"]

        response_text = next(
            (_extract_text(m.content) for m in reversed(messages) if isinstance(m, AIMessage) and m.content),
            "",
        )
        tool_trace = [f"{m.name}: {_extract_text(m.content)}" for m in messages if isinstance(m, ToolMessage)]
        proposal_ids = _extract_proposal_ids(tool_trace)
        tokens = sum(
            m.usage_metadata.get("total_tokens", 0)
            for m in messages
            if isinstance(m, AIMessage) and m.usage_metadata
        )

        db.add(
            AgentLog(
                user_id=uid,
                request_type="chat",
                model=settings.model_name,
                tool_calls="; ".join(tool_trace) or None,
                tokens=tokens or None,
                latency_ms=int((time.perf_counter() - started) * 1000),
                status=AgentStatus.success,
            )
        )
        await db.commit()

        return ChatResponse(response=response_text, analysis="; ".join(tool_trace), proposal_ids=proposal_ids)
    except Exception as e:
        db.add(
            AgentLog(
                user_id=uid,
                request_type="chat",
                model=settings.model_name,
                latency_ms=int((time.perf_counter() - started) * 1000),
                status=AgentStatus.error,
                error_message=str(e),
            )
        )
        await db.commit()
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.get("/status")
async def agent_status():
    """Kiểm tra trạng thái agent."""
    settings = get_settings()
    key_configured = bool(
        settings.google_api_key if settings.llm_provider == "google" else settings.openai_api_key
    )
    return {
        "status": "ready" if key_configured else "missing_api_key",
        "agent": "LangGraph ReAct Agent",
        "provider": settings.llm_provider,
        "model": settings.model_name,
    }
