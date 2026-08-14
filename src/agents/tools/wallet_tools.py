import json

from langchain_core.tools import BaseTool, tool
from sqlalchemy import or_, select

from src.db.base import AsyncSessionLocal
from src.db.models import ActionSource, ApprovalStatus, AuditLog, Category, Goal, TxType
from src.services.wallet import get_wallet_balance


def build_wallet_tools(user_id: int) -> list[BaseTool]:
    """Tools that PROPOSE moving money out of the user's (mocked) e-wallet — same HITL
    principle as src/agents/tools/action_tools.py: a pending AuditLog row is created,
    nothing actually moves until the user approves in the chat UI. The wallet has no
    balance of its own (src/services/wallet.py) — not connected to any real payment
    provider — it's just the same account balance every other transaction contributes
    to, which lets the agent demonstrate cash-flow-changing actions.
    """

    @tool
    async def propose_wallet_transfer_to_goal(goal_name: str, amount: int, reason: str = "") -> str:
        """Đề xuất chuyển tiền từ ví (mock) vào MỘT mục tiêu tiết kiệm cụ thể — dùng khi
        người dùng nói kiểu "chuyển 500k từ ví vào quỹ mua laptop", "nạp thêm 1 triệu cho
        mục tiêu du lịch".

        KHÔNG chuyển tiền ngay — chỉ tạo một đề xuất đang chờ người dùng phê duyệt trong
        giao diện chat, giống các đề xuất khác. Số dư ví thật sự được kiểm tra lại tại thời
        điểm phê duyệt (có thể đã thay đổi từ lúc tạo đề xuất).

        Args:
            goal_name: Tên mục tiêu tiết kiệm cần chuyển tiền vào (ví dụ "Mua laptop mới").
            amount: Số tiền cần chuyển (VND nguyên, dương).
            reason: Ghi chú thêm nếu người dùng có nhắc tới, để trống nếu không có.
        """
        if amount <= 0:
            return "Số tiền chuyển phải lớn hơn 0. Không thể tạo đề xuất."

        async with AsyncSessionLocal() as session:
            goals = (await session.scalars(select(Goal).where(Goal.user_id == user_id))).all()
            # Matched in Python, not SQL: SQLite's LOWER() is ASCII-only and mangles
            # Vietnamese diacritics — same reasoning as propose_budget_update.
            goal = next((g for g in goals if g.name.lower() == goal_name.lower()), None)
            if goal is None:
                return f"Không tìm thấy mục tiêu tiết kiệm '{goal_name}'. Không thể tạo đề xuất."

            balance = await get_wallet_balance(session, user_id)
            wallet_display = f"Số dư ví hiện tại: {balance:,}đ"
            if balance < amount:
                wallet_display += f" — CHƯA ĐỦ để chuyển {amount:,}đ, nhưng đề xuất vẫn được tạo để người dùng biết cần nạp thêm."

            proposal = AuditLog(
                user_id=user_id,
                action="Chuyển tiền từ ví vào mục tiêu",
                old_value=wallet_display,
                new_value=f"Chuyển {amount:,}đ vào '{goal.name}'",
                source=ActionSource.ai_agent,
                approval=ApprovalStatus.pending,
                result="pending",
                action_payload=json.dumps(
                    {
                        "type": "wallet_transfer_to_goal",
                        "goal_id": goal.id,
                        "amount": amount,
                        "reason": reason or None,
                    }
                ),
            )
            session.add(proposal)
            await session.commit()
            await session.refresh(proposal)

        return (
            f"Đã tạo đề xuất #{proposal.id}: chuyển {amount:,}đ từ ví vào mục tiêu '{goal.name}'. "
            f"{wallet_display}. Đề xuất đang chờ bạn phê duyệt trong khung chat — chưa có gì được chuyển."
        )

    @tool
    async def propose_wallet_transfer_to_person(
        recipient_name: str, amount: int, category_name: str = "", reason: str = ""
    ) -> str:
        """Đề xuất chuyển tiền từ ví (mock) cho MỘT người khác — dùng khi người dùng nói
        kiểu "chuyển 200k cho Nam", "trả Lan 500k tiền ăn trưa".

        KHÔNG chuyển tiền ngay — chỉ tạo một đề xuất đang chờ người dùng phê duyệt trong
        giao diện chat. Đây là chuyển khoản MOCK (không kết nối ví điện tử thật) — số tiền
        chỉ được trừ khỏi số dư ví nội bộ và ghi nhận thành một giao dịch chi.

        QUAN TRỌNG: chỉ đây tên người nhận, KHÔNG tự nói lên khoản tiền dùng để làm gì —
        nếu người dùng chưa nói rõ mục đích (ví dụ chỉ "chuyển 3 triệu cho Hoàng Thế Hùng"
        mà không kèm lý do), PHẢI hỏi lại bằng request_user_input trước khi gọi công cụ
        này, theo QUY TẮC KHÔNG ĐOÁN MÒ DANH MỤC — xem chi tiết trong system prompt.

        Args:
            recipient_name: Tên người nhận (ví dụ "Nam", "Lan").
            amount: Số tiền cần chuyển (VND nguyên, dương).
            category_name: Tên danh mục chi phù hợp với mục đích chuyển khoản (ví dụ "Ăn
                uống", "Trả nợ/mượn bạn bè"). Để trống nếu người dùng chủ động nói không
                rõ/không cần phân loại.
            reason: Lý do/ghi chú chuyển khoản nếu người dùng có nhắc tới, để trống nếu không có.
        """
        if amount <= 0:
            return "Số tiền chuyển phải lớn hơn 0. Không thể tạo đề xuất."
        if not recipient_name.strip():
            return "Cần tên người nhận để tạo đề xuất."

        async with AsyncSessionLocal() as session:
            category_id = None
            category_note = ""
            if category_name:
                # Matched in Python, not SQL: SQLite's LOWER() is ASCII-only and mangles
                # Vietnamese diacritics — same reasoning as propose_create_transaction.
                # Includes this user's personal categories, not just global ones.
                chi_categories = (
                    await session.scalars(
                        select(Category).where(
                            Category.type == TxType.chi,
                            or_(Category.user_id.is_(None), Category.user_id == user_id),
                        )
                    )
                ).all()
                matched = next((c for c in chi_categories if c.name.lower() == category_name.lower()), None)
                if matched:
                    category_id = matched.id
                else:
                    category_note = f" (không tìm thấy danh mục '{category_name}', để chưa phân loại)"

            balance = await get_wallet_balance(session, user_id)
            wallet_display = f"Số dư ví hiện tại: {balance:,}đ"
            if balance < amount:
                wallet_display += f" — CHƯA ĐỦ để chuyển {amount:,}đ, nhưng đề xuất vẫn được tạo để người dùng biết cần nạp thêm."

            proposal = AuditLog(
                user_id=user_id,
                action="Chuyển tiền từ ví cho người khác",
                old_value=wallet_display,
                new_value=f"Chuyển {amount:,}đ cho {recipient_name}",
                source=ActionSource.ai_agent,
                approval=ApprovalStatus.pending,
                result="pending",
                action_payload=json.dumps(
                    {
                        "type": "wallet_transfer_to_person",
                        "recipient_name": recipient_name,
                        "amount": amount,
                        "category_id": category_id,
                        "reason": reason or None,
                    }
                ),
            )
            session.add(proposal)
            await session.commit()
            await session.refresh(proposal)

        return (
            f"Đã tạo đề xuất #{proposal.id}: chuyển {amount:,}đ từ ví cho {recipient_name}{category_note}. "
            f"{wallet_display}. Đề xuất đang chờ bạn phê duyệt trong khung chat — chưa có gì được chuyển."
        )

    return [propose_wallet_transfer_to_goal, propose_wallet_transfer_to_person]
