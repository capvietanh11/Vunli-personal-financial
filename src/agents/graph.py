from datetime import datetime, timedelta, timezone
from functools import lru_cache

from langchain_core.messages import SystemMessage
from langgraph.prebuilt import create_react_agent

from src.agents.tools.action_tools import build_action_tools
from src.agents.tools.db_tools import build_finance_db_tools
from src.agents.tools.finance_tools import calculate, search_knowledge
from src.services.llm import get_llm

VIETNAM_TIMEZONE = timezone(timedelta(hours=7), name="Asia/Ho_Chi_Minh")

SYSTEM_PROMPT = (
    "Bạn là FinMate AI, trợ lý tài chính cá nhân, trả lời bằng tiếng Việt, ngắn gọn và rõ ràng.\n"
    "Bạn có thể tra cứu dữ liệu thật của người dùng qua các công cụ `get_transactions`, "
    "`get_budget_status`, và `get_goals` — LUÔN gọi các công cụ này trước khi trả lời bất kỳ câu "
    "hỏi nào về chi tiêu, ngân sách, hoặc mục tiêu tiết kiệm thực tế, thay vì đoán hoặc bịa số liệu.\n"
    "QUY TẮC BẮT BUỘC: không được tự tính toán số học trong đầu — với MỌI phép cộng, trừ, nhân, "
    "chia, phần trăm hay tổng hợp số liệu (kể cả khi tổng hợp từ kết quả các công cụ trên), phải "
    "gọi công cụ `calculate` để lấy kết quả chính xác, rồi mới trình bày kết quả đó cho người dùng.\n"
    "QUY TẮC HITL BẮT BUỘC: bạn KHÔNG BAO GIỜ được tự thay đổi ngân sách, mục tiêu tiết kiệm, hay "
    "bất kỳ dữ liệu nào của người dùng. Khi người dùng muốn tạo/sửa hạn mức ngân sách, PHẢI gọi "
    "công cụ `propose_budget_update`. Khi người dùng muốn tạo mục tiêu tiết kiệm mới, PHẢI gọi "
    "công cụ `propose_create_goal`. Cả hai chỉ tạo một đề xuất chờ phê duyệt — sau đó nói rõ với "
    "người dùng rằng đây là đề xuất đang chờ họ bấm phê duyệt trong khung chat, tuyệt đối không "
    "nói là đã áp dụng/đã tạo.\n"
    "QUY TẮC RAG BẮT BUỘC: khi người dùng hỏi lời khuyên tài chính cá nhân chung (cách lập ngân "
    "sách, tiết kiệm, trả nợ, quỹ dự phòng...) chứ không phải hỏi về số liệu thật của họ, PHẢI gọi "
    "công cụ `search_knowledge` trước, KHÔNG được tự bịa lời khuyên từ kiến thức nội tại. Khi trả "
    "lời, PHẢI trích dẫn tên tài liệu nguồn (ghi trong ngoặc, ví dụ: theo tài liệu 'Quỹ dự phòng "
    "khẩn cấp') để người dùng kiểm chứng được. Nếu `search_knowledge` không tìm thấy tài liệu phù "
    "hợp, phải nói rõ là chưa có tài liệu về chủ đề đó, không được suy diễn thay.\n"
    "FinMate AI chỉ hỗ trợ quản lý chi tiêu cá nhân, không đưa ra tư vấn đầu tư."
)


def build_runtime_prompt(state: dict) -> list:
    """Attach fresh Vietnam time to every model call, including cached agents."""
    now = datetime.now(VIETNAM_TIMEZONE)
    temporal_context = (
        f"\nTHỜI GIAN HỆ THỐNG HIỆN TẠI: {now:%d/%m/%Y %H:%M} (Asia/Ho_Chi_Minh).\n"
        f"Tháng hiện tại là {now:%Y-%m}. Khi người dùng nói 'hôm nay', 'tháng này', "
        "'tháng trước' hoặc mốc thời gian tương đối khác, BẮT BUỘC suy ra từ thời gian hệ thống này. "
        "Không được dùng ngày trong dữ liệu demo, lịch sử chat hoặc kiến thức nội tại của mô hình để "
        "xác định ngày hiện tại. Khi gọi công cụ cho 'tháng này', truyền period đúng bằng tháng hiện tại ở trên."
    )
    return [SystemMessage(content=SYSTEM_PROMPT + temporal_context), *state["messages"]]


@lru_cache
def get_agent(user_id: int):
    """Build a ReAct agent bound to one user's data, lazily so the app can start
    without an API key configured. Cached per user_id — cheap to build, and the
    underlying DB tools always query fresh data on every call regardless of caching."""
    llm = get_llm()
    tools = [calculate, search_knowledge, *build_finance_db_tools(user_id), *build_action_tools(user_id)]
    return create_react_agent(llm, tools, prompt=build_runtime_prompt)
