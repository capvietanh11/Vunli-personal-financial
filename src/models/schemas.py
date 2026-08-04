from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from src.db.models import ApprovalStatus, TxSource, TxStatus, TxType


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=5000, description="Tin nhắn từ user")
    user_id: int | None = Field(default=None, description="Bỏ trống để dùng user demo (chưa có auth thật)")


class ChatResponse(BaseModel):
    response: str = Field(..., description="Phản hồi từ agent")
    analysis: str = Field(default="", description="Phân tích nội bộ")
    proposal_ids: list[int] = Field(
        default_factory=list, description="Các đề xuất HITL (audit_logs, approval=pending) được tạo trong lượt này"
    )


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    icon: str
    color: str
    type: TxType
    is_default: bool


class TransactionCreate(BaseModel):
    tx_date: date
    description: str = Field(..., min_length=1, max_length=500)
    type: TxType
    category_id: int | None = None
    amount: int = Field(..., description="VND nguyên; dương = thu, âm = chi")
    payment_method: str | None = None
    note: str | None = None


class TransactionUpdate(BaseModel):
    tx_date: date | None = None
    description: str | None = Field(default=None, min_length=1, max_length=500)
    type: TxType | None = None
    category_id: int | None = None
    amount: int | None = None
    payment_method: str | None = None
    note: str | None = None
    status: TxStatus | None = None


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    category_id: int | None
    tx_date: date
    description: str
    type: TxType
    amount: int
    payment_method: str | None
    note: str | None
    status: TxStatus
    source: TxSource
    created_at: datetime


class BudgetCreate(BaseModel):
    category_id: int
    period: str = Field(..., pattern=r"^\d{4}-\d{2}$", description='"YYYY-MM"')
    limit_amount: int = Field(..., gt=0)


class BudgetOut(BaseModel):
    id: int
    user_id: int
    category_id: int
    category_name: str
    period: str
    limit_amount: int
    spent: int = Field(..., description="Tổng chi tiêu thực tế trong kỳ, tính từ transactions")


class GoalCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    icon: str = "🎯"
    target_amount: int = Field(..., gt=0)
    deadline: date | None = None


class GoalContribution(BaseModel):
    amount: int = Field(..., description="Số tiền góp thêm vào mục tiêu (VND)")


class GoalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    icon: str
    target_amount: int
    saved_amount: int
    deadline: date | None
    created_at: datetime


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    action: str
    old_value: str | None
    new_value: str | None
    source: str
    approval: ApprovalStatus
    result: str
    created_at: datetime


class ProposalOut(BaseModel):
    id: int
    user_id: int | None
    action: str
    old_value: str | None
    new_value: str | None
    category_name: str | None
    approval: ApprovalStatus
    result: str
    created_at: datetime
