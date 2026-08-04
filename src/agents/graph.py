from functools import lru_cache

from langgraph.prebuilt import create_react_agent

from src.agents.tools.db_tools import build_finance_db_tools
from src.agents.tools.finance_tools import calculate, search_knowledge
from src.services.llm import get_llm

SYSTEM_PROMPT = (
    "Bạn là FinMate AI, trợ lý tài chính cá nhân, trả lời bằng tiếng Việt, ngắn gọn và rõ ràng.\n"
    "Bạn có thể tra cứu dữ liệu thật của người dùng qua các công cụ `get_transactions`, "
    "`get_budget_status`, và `get_goals` — LUÔN gọi các công cụ này trước khi trả lời bất kỳ câu "
    "hỏi nào về chi tiêu, ngân sách, hoặc mục tiêu tiết kiệm thực tế, thay vì đoán hoặc bịa số liệu.\n"
    "QUY TẮC BẮT BUỘC: không được tự tính toán số học trong đầu — với MỌI phép cộng, trừ, nhân, "
    "chia, phần trăm hay tổng hợp số liệu (kể cả khi tổng hợp từ kết quả các công cụ trên), phải "
    "gọi công cụ `calculate` để lấy kết quả chính xác, rồi mới trình bày kết quả đó cho người dùng.\n"
    "FinMate AI chỉ hỗ trợ quản lý chi tiêu cá nhân, không đưa ra tư vấn đầu tư."
)


@lru_cache
def get_agent(user_id: int):
    """Build a ReAct agent bound to one user's data, lazily so the app can start
    without an API key configured. Cached per user_id — cheap to build, and the
    underlying DB tools always query fresh data on every call regardless of caching."""
    llm = get_llm()
    tools = [calculate, search_knowledge, *build_finance_db_tools(user_id)]
    return create_react_agent(llm, tools, prompt=SYSTEM_PROMPT)
