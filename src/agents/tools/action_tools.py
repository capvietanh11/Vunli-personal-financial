import json
from datetime import date

from langchain_core.tools import BaseTool, tool
from sqlalchemy import select

from src.db.base import AsyncSessionLocal
from src.db.models import ActionSource, ApprovalStatus, AuditLog, Budget, Category, TxType


def build_action_tools(user_id: int) -> list[BaseTool]:
    """Tools that PROPOSE a write instead of performing it directly.

    Each proposal is stored as a pending AuditLog row (approval=pending,
    source=ai_agent) with a JSON action_payload describing the write to apply.
    Nothing is actually changed until a human approves it via the
    /api/v1/proposals/{id}/approve endpoint — the agent must never claim the
    change has already taken effect.
    """

    @tool
    async def propose_budget_update(category_name: str, period: str, new_limit_amount: int, reason: str) -> str:
        """Đề xuất tạo hoặc cập nhật hạn mức ngân sách cho một danh mục chi tiêu.

        KHÔNG áp dụng thay đổi ngay — chỉ tạo một đề xuất đang chờ người dùng phê duyệt
        trong giao diện chat. Luôn nói rõ với người dùng rằng đây là đề xuất chờ duyệt,
        không phải thay đổi đã áp dụng.

        Args:
            category_name: Tên danh mục chi tiêu (ví dụ: "Ăn uống").
            period: Tháng áp dụng, định dạng "YYYY-MM".
            new_limit_amount: Hạn mức đề xuất (VND nguyên, dương).
            reason: Lý do đề xuất, giải thích ngắn gọn cho người dùng.
        """
        async with AsyncSessionLocal() as session:
            # Matched in Python, not SQL: SQLite's LOWER() is ASCII-only and mangles
            # Vietnamese diacritics (e.g. "Ăn uống"), so a SQL-side case-insensitive
            # compare would silently miss real categories.
            chi_categories = (await session.scalars(select(Category).where(Category.type == TxType.chi))).all()
            category = next((c for c in chi_categories if c.name.lower() == category_name.lower()), None)
            if category is None:
                return f"Không tìm thấy danh mục chi tiêu '{category_name}'. Không thể tạo đề xuất."

            existing = await session.scalar(
                select(Budget).where(
                    Budget.user_id == user_id, Budget.category_id == category.id, Budget.period == period
                )
            )
            old_display = f"{existing.limit_amount:,}đ" if existing else "Không giới hạn"
            new_display = f"{new_limit_amount:,}đ"

            proposal = AuditLog(
                user_id=user_id,
                action="Cập nhật ngân sách",
                old_value=old_display,
                new_value=new_display,
                source=ActionSource.ai_agent,
                approval=ApprovalStatus.pending,
                result="pending",
                action_payload=json.dumps(
                    {
                        "type": "update_budget",
                        "category_id": category.id,
                        "period": period,
                        "new_limit_amount": new_limit_amount,
                        "reason": reason,
                    }
                ),
            )
            session.add(proposal)
            await session.commit()
            await session.refresh(proposal)

        return (
            f"Đã tạo đề xuất #{proposal.id}: cập nhật ngân sách {category.name} tháng {period} "
            f"từ {old_display} thành {new_display}. Lý do: {reason}. "
            "Đề xuất đang chờ bạn phê duyệt trong khung chat — chưa có gì thay đổi."
        )

    @tool
    async def propose_create_goal(name: str, target_amount: int, deadline: str = "", icon: str = "🎯") -> str:
        """Đề xuất tạo một mục tiêu tiết kiệm mới cho người dùng.

        KHÔNG tạo mục tiêu ngay — chỉ tạo một đề xuất đang chờ người dùng phê duyệt
        trong giao diện chat. Luôn nói rõ với người dùng rằng đây là đề xuất chờ duyệt,
        không phải mục tiêu đã được tạo.

        Args:
            name: Tên mục tiêu tiết kiệm (ví dụ: "Mua xe máy").
            target_amount: Số tiền mục tiêu cần đạt được (VND nguyên, dương).
            deadline: Hạn hoàn thành, định dạng "YYYY-MM-DD". Để trống nếu không có hạn.
            icon: Emoji đại diện cho mục tiêu (mặc định "🎯").
        """
        if target_amount <= 0:
            return "Số tiền mục tiêu phải lớn hơn 0. Không thể tạo đề xuất."

        parsed_deadline: date | None = None
        if deadline:
            try:
                parsed_deadline = date.fromisoformat(deadline)
            except ValueError:
                return f"Định dạng ngày '{deadline}' không hợp lệ. Vui lòng dùng định dạng YYYY-MM-DD."

        deadline_display = parsed_deadline.isoformat() if parsed_deadline else "không có hạn"

        async with AsyncSessionLocal() as session:
            proposal = AuditLog(
                user_id=user_id,
                action="Tạo mục tiêu tiết kiệm",
                old_value=None,
                new_value=f"{name}: {target_amount:,}đ, hạn {deadline_display}",
                source=ActionSource.ai_agent,
                approval=ApprovalStatus.pending,
                result="pending",
                action_payload=json.dumps(
                    {
                        "type": "create_goal",
                        "name": name,
                        "target_amount": target_amount,
                        "deadline": parsed_deadline.isoformat() if parsed_deadline else None,
                        "icon": icon,
                    }
                ),
            )
            session.add(proposal)
            await session.commit()
            await session.refresh(proposal)

        return (
            f"Đã tạo đề xuất #{proposal.id}: tạo mục tiêu tiết kiệm '{name}' với số tiền mục tiêu "
            f"{target_amount:,}đ, hạn {deadline_display}. Đề xuất đang chờ bạn phê duyệt trong khung chat — "
            "chưa có gì được tạo."
        )

    return [propose_budget_update, propose_create_goal]
