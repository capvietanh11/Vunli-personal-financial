import re
import time
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.graph import get_agent
from src.config import get_settings
from src.db.base import get_db
from src.db.models import AgentLog, AgentStatus, ChatMessage, ChatRole, User
from src.models.schemas import ChartData, ChatMessageOut, ChatRequest, ChatResponse, UserInputRequest
from src.services.auth import get_current_user

router = APIRouter()

# How many prior turns (user + AI messages combined) to feed back to the agent as
# context — bounds token usage as a single-thread conversation grows indefinitely.
MAX_HISTORY_MESSAGES = 20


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


def _extract_user_input_request(messages: list) -> UserInputRequest | None:
    """If the agent called request_user_input this turn, read the args straight off
    the tool call (not the tool's return text) so the frontend can render a real
    interactive widget instead of the model's own free-text phrasing."""
    for m in messages:
        if isinstance(m, AIMessage) and m.tool_calls:
            for tc in m.tool_calls:
                if tc["name"] == "request_user_input":
                    return UserInputRequest(
                        input_type=tc["args"].get("input_type", "date"),
                        prompt=tc["args"].get("prompt", ""),
                        options=tc["args"].get("options"),
                    )
    return None


def _extract_chart_data(messages: list) -> ChartData | None:
    """If the agent called request_chart this turn, read the real numbers off the
    ToolMessage's artifact — computed server-side straight from the DB — rather than
    anything the model said, so the chart the frontend draws can't drift from reality."""
    for m in messages:
        if isinstance(m, ToolMessage) and m.name == "request_chart" and m.artifact:
            return ChartData(**m.artifact)
    return None


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
) -> ChatResponse:
    """Chat với AI agent, có quyền truy cập dữ liệu tài chính thật của người dùng."""
    settings = get_settings()
    uid = user.id
    started = time.perf_counter()

    try:
        history_rows = (
            await db.scalars(
                select(ChatMessage)
                .where(ChatMessage.user_id == uid)
                .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
                .limit(MAX_HISTORY_MESSAGES)
            )
        ).all()
        history_messages = [
            HumanMessage(content=m.content) if m.role == ChatRole.user else AIMessage(content=m.content)
            for m in reversed(history_rows)
        ]

        # Fresh per request (never baked into the cached agent's static system prompt,
        # which would go stale) — without this the model has no way to resolve "hôm
        # nay"/"tháng này" and silently guesses a wrong date from its training data.
        today_note = SystemMessage(
            content=f"Hôm nay là ngày {date.today().isoformat()} (định dạng YYYY-MM-DD). "
            "Dùng ngày này để tính 'hôm nay', 'hôm qua', 'tháng này', 'tháng trước'... khi "
            "người dùng không nêu rõ ngày/tháng cụ thể."
        )

        agent = get_agent(uid)
        result = await agent.ainvoke(
            {"messages": [today_note, *history_messages, HumanMessage(content=request.message)]}
        )
        messages = result["messages"]

        response_text = next(
            (_extract_text(m.content) for m in reversed(messages) if isinstance(m, AIMessage) and m.content),
            "",
        )
        tool_trace = [f"{m.name}: {_extract_text(m.content)}" for m in messages if isinstance(m, ToolMessage)]
        proposal_ids = _extract_proposal_ids(tool_trace)
        user_input_request = _extract_user_input_request(messages)
        chart_data = _extract_chart_data(messages)
        tokens = sum(
            m.usage_metadata.get("total_tokens", 0)
            for m in messages
            if isinstance(m, AIMessage) and m.usage_metadata
        )

        db.add(ChatMessage(user_id=uid, role=ChatRole.user, content=request.message))
        db.add(
            ChatMessage(
                user_id=uid,
                role=ChatRole.ai,
                content=response_text,
                proposal_id=proposal_ids[0] if proposal_ids else None,
            )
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

        return ChatResponse(
            response=response_text,
            analysis="; ".join(tool_trace),
            proposal_ids=proposal_ids,
            user_input_request=user_input_request,
            chart_data=chart_data,
        )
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


@router.get("/chat/history", response_model=list[ChatMessageOut])
async def get_chat_history(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    """Single continuous conversation thread per user, oldest first."""
    rows = (
        await db.scalars(
            select(ChatMessage)
            .where(ChatMessage.user_id == user.id)
            .order_by(ChatMessage.created_at, ChatMessage.id)
        )
    ).all()
    return rows


@router.delete("/chat/history", status_code=204)
async def clear_chat_history(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    await db.execute(delete(ChatMessage).where(ChatMessage.user_id == user.id))
    await db.commit()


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
