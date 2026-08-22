import logging
import re
import time

from fastapi import APIRouter, Depends, HTTPException
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.graph import get_agent
from src.config import get_settings
from src.db.base import get_db
from src.db.models import AgentLog, AgentStatus, AgentToolCall, ChatMessage, ChatRole, RagQueryLog, User, UserMemory
from src.models.schemas import (
    BudgetCard,
    ChartData,
    ChatMessageFeedbackRequest,
    ChatMessageOut,
    ChatRequest,
    ChatResponse,
    DashboardSummary,
    GoalSimulation,
    TransactionDetail,
    TransactionListData,
    UserInputRequest,
    WebCitation,
)
from src.services.auth import get_current_user
from src.services.cost import compute_cost_usd
from src.services.llm import llm_api_key_configured, resolved_llm_model_name
from src.services.request_context import request_id_var
from src.services.system_settings import is_chat_enabled
from src.services.tool_tracking import ToolCallTracker

logger = logging.getLogger(__name__)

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


_CHART_TOOL_NAMES = {
    "chart_spending_by_category", "chart_income_vs_expense", "chart_goal_progress",
    "chart_category_over_time", "chart_spending_by_day",
}


def _extract_chart_data(messages: list) -> ChartData | None:
    """If the agent called one of the chart_* tools this turn, read the real numbers off
    the ToolMessage's artifact — computed server-side straight from the DB — rather than
    anything the model said, so the chart the frontend draws can't drift from reality."""
    for m in messages:
        if isinstance(m, ToolMessage) and m.name in _CHART_TOOL_NAMES and m.artifact:
            return ChartData(**m.artifact)
    return None


def _extract_dashboard_data(messages: list) -> DashboardSummary | None:
    """If the agent called request_dashboard_summary this turn, read the numbers off the
    ToolMessage's artifact — computed server-side straight from the DB — same as charts."""
    for m in messages:
        if isinstance(m, ToolMessage) and m.name == "request_dashboard_summary" and m.artifact:
            return DashboardSummary(**m.artifact)
    return None


def _extract_budget_card(messages: list) -> BudgetCard | None:
    """If the agent called request_budget_card this turn, read the numbers off the
    ToolMessage's artifact — computed server-side straight from the DB, same as charts."""
    for m in messages:
        if isinstance(m, ToolMessage) and m.name == "request_budget_card" and m.artifact:
            return BudgetCard(**m.artifact)
    return None


def _extract_goal_simulation(messages: list) -> GoalSimulation | None:
    """If the agent called simulate_scenario this turn, read the projection off the
    ToolMessage's artifact — computed server-side straight from the DB, same as charts."""
    for m in messages:
        if isinstance(m, ToolMessage) and m.name == "simulate_scenario" and m.artifact:
            return GoalSimulation(**m.artifact)
    return None


def _extract_transaction_list(messages: list) -> TransactionListData | None:
    """If the agent called get_transactions this turn, read the rows off the
    ToolMessage's artifact — computed server-side straight from the DB, same as charts."""
    for m in messages:
        if isinstance(m, ToolMessage) and m.name == "get_transactions" and m.artifact:
            return TransactionListData(**m.artifact)
    return None


def _extract_transaction_detail(messages: list) -> TransactionDetail | None:
    """If the agent called get_transaction_detail this turn, read the fields off the
    ToolMessage's artifact — computed server-side straight from the DB, same as charts."""
    for m in messages:
        if isinstance(m, ToolMessage) and m.name == "get_transaction_detail" and m.artifact:
            return TransactionDetail(**m.artifact)
    return None


def _extract_suggested_replies(messages: list) -> list[str]:
    """If the agent called suggest_replies this turn, read the args straight off the tool
    call — these are just navigation text, not computed data, so no artifact is needed."""
    for m in messages:
        if isinstance(m, AIMessage) and m.tool_calls:
            for tc in m.tool_calls:
                if tc["name"] == "suggest_replies":
                    raw = tc["args"].get("suggestions", []) or []
                    return [s.strip() for s in raw if isinstance(s, str) and s.strip()][:4]
    return []


# Fallback for when the model writes suggestions out as prose bullets instead of
# actually calling suggest_replies (small/fast models don't always follow the tool-use
# instruction reliably, and don't consistently use the "Gợi ý:" header the prompt asks
# for either) — parsed out of the trailing bullet block so the frontend still gets
# clickable chips instead of dead text, and the duplicate list is stripped from the
# displayed message. Two patterns, tried in order:
#  1. An explicit "Gợi ý:" / "Gợi ý tiếp theo:" header followed by bullets.
#  2. Just a short trailing bullet list with no header at all.
# A line length cap keeps #2 from swallowing a genuine informational bullet list (e.g.
# "50% cho nhu cầu thiết yếu: tiền nhà, điện nước...") — real suggestions are short
# action phrases, real content bullets run much longer.
_SUGGESTION_HEADER_BLOCK_RE = re.compile(
    r"(?:^|\n)[ \t]*[-*_]{0,3}[ \t]*Gợi ý(?:\s+tiếp theo)?[ \t]*:[ \t]*[-*_]{0,3}[ \t]*\n((?:[ \t]*[-*][ \t]*.+\n?)+)",
    re.IGNORECASE,
)
_TRAILING_BULLETS_RE = re.compile(r"(?:^|\n)\n((?:[ \t]*[-*][ \t]*.+\n?){2,4})$")
_BULLET_LINE_RE = re.compile(r"^[ \t]*[-*][ \t]*(.+?)[ \t]*$", re.MULTILINE)
_MAX_SUGGESTION_LINE_LEN = 60


def _parse_suggestion_bullets(block: str) -> list[str] | None:
    """Cleaned bullet items, or None if any line looks like real content (too long)
    rather than a short clickable suggestion phrase."""
    items = []
    for line in _BULLET_LINE_RE.findall(block):
        item = line.strip().strip("[]").strip()
        item = re.sub(r"^[*_]+|[*_]+$", "", item).strip()
        if not item:
            continue
        if len(item) > _MAX_SUGGESTION_LINE_LEN:
            return None
        items.append(item)
    return items or None


def _extract_fallback_suggestions(text: str) -> tuple[str, list[str]]:
    stripped = text.rstrip()

    header_match = _SUGGESTION_HEADER_BLOCK_RE.search(stripped)
    if header_match:
        items = _parse_suggestion_bullets(header_match.group(1))
        if items:
            return stripped[: header_match.start()].rstrip(), items[:4]

    trailing_match = _TRAILING_BULLETS_RE.search(stripped)
    if trailing_match:
        items = _parse_suggestion_bullets(trailing_match.group(1))
        if items:
            return stripped[: trailing_match.start()].rstrip(), items[:4]

    return text, []


# Small/fast models default to closing an informational answer (after search_knowledge/
# research_web) with a generic "want to know more?" question instead of calling
# suggest_replies, despite the prompt explicitly forbidding this pattern by name (see
# graph.py QUY TẮC GỢI Ý TIẾP THEO) — reinforcing the instruction three times didn't fix
# it reliably. Strips the dead-end question rather than leaving text the user can't act
# on; deliberately narrow (only "Bạn có ... không?") so it never eats a real clarifying
# question the agent needs an actual answer to continue (e.g. request_user_input flows).
_GENERIC_CLOSING_QUESTION_RE = re.compile(r"(?:^|\n)[ \t]*Bạn có[^\n?]{0,80}?không\?[ \t]*$")


def _strip_generic_closing_question(text: str) -> str:
    return _GENERIC_CLOSING_QUESTION_RE.sub("", text).rstrip()


_CITATION_TOOL_NAMES = {"research_web", "search_knowledge"}


def _extract_web_citations(messages: list) -> list[WebCitation]:
    """Read citations from web-research and local-knowledge tool artifacts, not model
    prose — covers both source kinds the agent might cite in one turn."""
    citations = []
    seen: set[tuple[str, str]] = set()
    for message in messages:
        if not isinstance(message, ToolMessage) or message.name not in _CITATION_TOOL_NAMES or not message.artifact:
            continue
        for raw_citation in message.artifact.get("citations", []):
            try:
                citation = WebCitation(**raw_citation)
            except Exception:
                continue
            key = (citation.title, citation.url)
            if key in seen:
                continue
            seen.add(key)
            citations.append(citation)
    return citations


async def _load_memory_messages(db: AsyncSession, user_id: int) -> list[SystemMessage]:
    """Durable facts the agent has remembered about this user (src/db/models.py
    UserMemory), prepended as an extra system message so the agent has them in context
    even outside the ~20-message history window. Empty list when the user has none —
    never fabricates memory content."""
    memories = (
        await db.scalars(select(UserMemory.content).where(UserMemory.user_id == user_id).order_by(UserMemory.created_at))
    ).all()
    if not memories:
        return []
    bullet_list = "\n".join(f"- {content}" for content in memories)
    return [SystemMessage(content=f"Điều bạn đã biết về người dùng này từ trước (do chính họ chia sẻ):\n{bullet_list}")]


def _rag_query_log_rows(agent_log_id: int, messages: list) -> list[RagQueryLog]:
    """One row per search_knowledge/research_web call this turn (there can be more than
    one, and a turn can use both), read straight from the tool artifact set in
    finance_tools.py/web_tools.py — real query text and result count, not inferred from
    whether the call raised."""
    rows = []
    for message in messages:
        if not isinstance(message, ToolMessage) or message.name not in _CITATION_TOOL_NAMES or not message.artifact:
            continue
        query = message.artifact.get("query")
        if not query:
            continue
        cited_titles = "; ".join(c["title"] for c in message.artifact.get("citations", []))
        rows.append(
            RagQueryLog(
                agent_log_id=agent_log_id,
                tool_name=message.name,
                query=query[:500],
                result_count=message.artifact.get("result_count", 0),
                cited_titles=cited_titles or None,
            )
        )
    return rows


def _tool_call_rows(agent_log_id: int, tracker: ToolCallTracker) -> list[AgentToolCall]:
    """Structured per-tool-call rows from a completed (or partially completed, on the
    error path) agent turn — real latency/success from the callback tracker, not
    guessed from tool return text."""
    return [
        AgentToolCall(
            agent_log_id=agent_log_id,
            tool_name=call["name"],
            duration_ms=call["duration_ms"],
            success=call["success"],
            error_message=call["error"],
        )
        for call in tracker.calls
    ]


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
) -> ChatResponse:
    """Chat với AI agent, có quyền truy cập dữ liệu tài chính thật của người dùng."""
    if not await is_chat_enabled(db):
        raise HTTPException(
            status_code=503, detail="Vunli AI đang tạm dừng phục vụ để bảo trì. Vui lòng thử lại sau."
        )

    uid = user.id
    started = time.perf_counter()
    tracker = ToolCallTracker()
    request_id = request_id_var.get()
    settings = get_settings()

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
        memory_messages = await _load_memory_messages(db, uid)

        # Today's date/time is injected fresh on every call via graph.py's
        # build_runtime_prompt (Vietnam-timezone-aware), not baked in here.
        agent = get_agent(uid)
        result = await agent.ainvoke(
            {"messages": [*memory_messages, *history_messages, HumanMessage(content=request.message)]},
            config={"callbacks": [tracker]},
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
        dashboard_data = _extract_dashboard_data(messages)
        budget_card = _extract_budget_card(messages)
        goal_simulation = _extract_goal_simulation(messages)
        transaction_list = _extract_transaction_list(messages)
        transaction_detail = _extract_transaction_detail(messages)
        suggested_replies = _extract_suggested_replies(messages)
        if suggested_replies:
            # suggest_replies was actually called — that's authoritative, but the model
            # sometimes *also* writes the same suggestions out as prose; strip the
            # duplicate so it isn't shown twice (once as text, once as real chips).
            response_text, _ = _extract_fallback_suggestions(response_text)
        else:
            response_text, suggested_replies = _extract_fallback_suggestions(response_text)
            used_rag_or_web_tool = any(
                isinstance(m, ToolMessage) and m.name in _CITATION_TOOL_NAMES for m in messages
            )
            if not suggested_replies and used_rag_or_web_tool:
                response_text = _strip_generic_closing_question(response_text)
        citations = _extract_web_citations(messages)
        ai_messages_with_usage = [m for m in messages if isinstance(m, AIMessage) and m.usage_metadata]
        tokens = sum(m.usage_metadata.get("total_tokens", 0) for m in ai_messages_with_usage)
        prompt_tokens = sum(m.usage_metadata.get("input_tokens", 0) for m in ai_messages_with_usage) or None
        completion_tokens = sum(m.usage_metadata.get("output_tokens", 0) for m in ai_messages_with_usage) or None
        model_name = resolved_llm_model_name()
        cost_usd = compute_cost_usd(model_name, prompt_tokens, completion_tokens)

        db.add(ChatMessage(user_id=uid, role=ChatRole.user, content=request.message))
        ai_chat_message = ChatMessage(
            user_id=uid,
            role=ChatRole.ai,
            content=response_text,
            proposal_id=proposal_ids[0] if proposal_ids else None,
        )
        db.add(ai_chat_message)
        agent_log = AgentLog(
            request_id=request_id,
            user_id=uid,
            request_type="chat",
            model=model_name,
            prompt_version=settings.prompt_version,
            agent_version=settings.agent_version,
            tool_calls="; ".join(tool_trace) or None,
            tokens=tokens or None,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=cost_usd,
            latency_ms=int((time.perf_counter() - started) * 1000),
            status=AgentStatus.success,
        )
        db.add(agent_log)
        # Assigns autoincrement ids to every pending object above, including
        # ai_chat_message — read its id now, before commit expires the attribute.
        await db.flush()
        message_id = ai_chat_message.id
        db.add_all(_tool_call_rows(agent_log.id, tracker))
        db.add_all(_rag_query_log_rows(agent_log.id, messages))
        await db.commit()

        return ChatResponse(
            response=response_text,
            analysis="; ".join(tool_trace),
            message_id=message_id,
            proposal_ids=proposal_ids,
            user_input_request=user_input_request,
            chart_data=chart_data,
            dashboard_data=dashboard_data,
            budget_card=budget_card,
            goal_simulation=goal_simulation,
            transaction_list=transaction_list,
            transaction_detail=transaction_detail,
            suggested_replies=suggested_replies,
            citations=citations,
        )
    except Exception as e:
        logger.error("Chat request failed for user_id=%s", uid, exc_info=True)
        agent_log = AgentLog(
            request_id=request_id,
            user_id=uid,
            request_type="chat",
            model=resolved_llm_model_name(),
            prompt_version=settings.prompt_version,
            agent_version=settings.agent_version,
            tool_calls="; ".join(f"{c['name']}: {'ok' if c['success'] else c['error']}" for c in tracker.calls) or None,
            latency_ms=int((time.perf_counter() - started) * 1000),
            status=AgentStatus.error,
            error_message=str(e),
        )
        db.add(agent_log)
        await db.flush()  # assign agent_log.id before writing dependent AgentToolCall rows
        # Best-effort trace of whichever tools ran before the failure — otherwise a
        # mid-chain error loses all visibility into which tools succeeded first.
        db.add_all(_tool_call_rows(agent_log.id, tracker))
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


@router.patch("/chat/history/{message_id}/feedback", response_model=ChatMessageOut)
async def set_message_feedback(
    message_id: int,
    payload: ChatMessageFeedbackRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Thumbs up/down on one AI message — the app's only signal of perceived answer
    quality, surfaced in admin as a feedback rate. Pass feedback=null to clear it."""
    message = await db.get(ChatMessage, message_id)
    if message is None or message.user_id != user.id or message.role != ChatRole.ai:
        raise HTTPException(status_code=404, detail="Message not found")
    message.feedback = payload.feedback
    await db.commit()
    await db.refresh(message)
    return message


@router.get("/status")
async def agent_status():
    """Kiểm tra trạng thái agent."""
    settings = get_settings()
    key_configured = llm_api_key_configured()
    return {
        "status": "ready" if key_configured else "missing_api_key",
        "agent": "LangGraph ReAct Agent",
        "provider": settings.llm_provider,
        "model": resolved_llm_model_name(),
    }
