from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.db.models import (
    AccountStatus,
    AgentStatus,
    ApprovalStatus,
    AuthProvider,
    BalanceSource,
    BankConnectionStatus,
    ChatRole,
    ClassificationStatus,
    NotificationSeverity,
    NotificationType,
    RecurringFrequency,
    RecurringStatus,
    Role,
    TxSource,
    TxStatus,
    TxType,
)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=5000, description="Tin nhắn từ user")


class UserInputRequest(BaseModel):
    input_type: Literal["date", "choice", "amount", "confirm"]
    prompt: str
    options: list[str] | None = None


class ChartPoint(BaseModel):
    label: str
    value: int | None = None
    income: int | None = None
    expense: int | None = None
    target: int | None = Field(default=None, description="Đặt cho goal_progress — mục tiêu cần đạt, để vẽ thanh 'còn thiếu'")
    color: str | None = None


class ChartData(BaseModel):
    chart_type: Literal["pie", "bar"]
    title: str
    data: list[ChartPoint]


class DashboardCategoryStat(BaseModel):
    name: str
    amount: int


class DashboardBudgetStat(BaseModel):
    total: int
    over_limit: int


class DashboardGoalStat(BaseModel):
    count: int
    total_saved: int
    total_target: int


class DashboardSummary(BaseModel):
    period: str
    income: int
    expense: int
    balance: int
    savings_rate: float | None = None
    top_category: DashboardCategoryStat | None = None
    budget: DashboardBudgetStat
    goals: DashboardGoalStat


class BudgetCard(BaseModel):
    category: str
    icon: str
    color: str
    period: str
    spent: int
    limit: int
    remaining: int
    days_left: int


class TransactionListItem(BaseModel):
    code: str
    tx_date: date
    description: str
    category_name: str | None = None
    type: TxType
    amount: int


class TransactionListData(BaseModel):
    transactions: list[TransactionListItem]


class TransactionDetail(BaseModel):
    code: str
    tx_date: date
    description: str
    category_name: str | None = None
    type: TxType
    amount: int
    payment_method: str | None = None
    note: str | None = None
    status: TxStatus
    source: TxSource
    created_at: datetime


class GoalSimulationPoint(BaseModel):
    month: str
    projected_saved: int


class GoalProjection(BaseModel):
    goal_name: str
    icon: str
    target_amount: int
    saved_amount: int
    remaining: int
    months_needed: int | None = Field(
        default=None, description="Số tháng cần để đạt mục tiêu với kịch bản này, None nếu kịch bản không tạo thêm tiết kiệm"
    )
    timeline: list[GoalSimulationPoint]


class GoalSimulation(BaseModel):
    avg_income: int
    avg_expense: int
    current_net: int
    extra_monthly_savings: int
    new_net: int
    horizon_months: int
    projections: list[GoalProjection]


class WebCitation(BaseModel):
    title: str
    url: str
    cited_text: str | None = None
    source_tier: Literal["official", "academic", "nonprofit", "standard", "internal"] = "standard"


class ChatResponse(BaseModel):
    citations: list[WebCitation] = Field(
        default_factory=list,
        description="Web citations returned by OpenAI web search grounding for this chat turn",
    )
    response: str = Field(..., description="Phản hồi từ agent")
    analysis: str = Field(default="", description="Phân tích nội bộ")
    message_id: int | None = Field(
        default=None, description="id của ChatMessage AI vừa tạo, dùng để gửi feedback (thumbs up/down)"
    )
    proposal_ids: list[int] = Field(
        default_factory=list, description="Các đề xuất HITL (audit_logs, approval=pending) được tạo trong lượt này"
    )
    user_input_request: UserInputRequest | None = Field(
        default=None, description="Đặt khi agent gọi request_user_input — frontend hiển thị widget tương ứng"
    )
    chart_data: ChartData | None = Field(
        default=None,
        description="Đặt khi agent gọi request_chart — số liệu tính thẳng từ DB, frontend vẽ biểu đồ trực tiếp",
    )
    dashboard_data: DashboardSummary | None = Field(
        default=None,
        description="Đặt khi agent gọi request_dashboard_summary — tổng quan tài chính thu gọn, số liệu tính thẳng từ DB",
    )
    budget_card: BudgetCard | None = Field(
        default=None,
        description="Đặt khi agent gọi request_budget_card — thẻ ngân sách một danh mục, số liệu tính thẳng từ DB",
    )
    goal_simulation: GoalSimulation | None = Field(
        default=None,
        description="Đặt khi agent gọi simulate_scenario — dự phóng what-if lên các mục tiêu tiết kiệm, số liệu tính thẳng từ DB",
    )
    transaction_list: TransactionListData | None = Field(
        default=None,
        description="Đặt khi agent gọi get_transactions — danh sách giao dịch kèm mã bấm được, số liệu tính thẳng từ DB",
    )
    transaction_detail: TransactionDetail | None = Field(
        default=None,
        description="Đặt khi agent gọi get_transaction_detail — chi tiết một giao dịch theo mã, số liệu tính thẳng từ DB",
    )
    suggested_replies: list[str] = Field(
        default_factory=list,
        description="Đặt khi agent gọi suggest_replies — gợi ý câu tiếp theo hiển thị dạng nút bấm",
    )


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: ChatRole
    content: str
    proposal_id: int | None
    feedback: Literal["up", "down"] | None = None
    created_at: datetime


class ChatMessageFeedbackRequest(BaseModel):
    feedback: Literal["up", "down"] | None = Field(
        default=None, description="null xoá đánh giá đã có"
    )


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    icon: str
    color: str
    type: TxType
    is_default: bool
    user_id: int | None = Field(default=None, description="None = danh mục chung; có giá trị = danh mục riêng của user đó")


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    icon: str = "📦"
    color: str = "#94a3b8"
    type: TxType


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
    bank_account_id: int | None = None
    tx_date: date
    description: str
    type: TxType
    amount: int
    payment_method: str | None
    note: str | None
    status: TxStatus
    source: TxSource
    reference_code: str | None = None
    classification_confidence: float | None = None
    classification_status: ClassificationStatus | None = None
    created_at: datetime


class BudgetCreate(BaseModel):
    category_id: int
    period: str = Field(..., pattern=r"^\d{4}-\d{2}$", description='"YYYY-MM"')
    limit_amount: int = Field(..., gt=0)


class BudgetUpdate(BaseModel):
    limit_amount: int = Field(..., gt=0)


class BudgetOut(BaseModel):
    id: int
    user_id: int
    category_id: int
    category_name: str
    period: str
    limit_amount: int
    spent: int = Field(..., description="Tổng chi tiêu thực tế trong kỳ, tính từ transactions")


class OverallBudgetCreate(BaseModel):
    period: str = Field(..., pattern=r"^\d{4}-\d{2}$", description='"YYYY-MM"')
    limit_amount: int = Field(..., gt=0)


class OverallBudgetUpdate(BaseModel):
    limit_amount: int = Field(..., gt=0)


class OverallBudgetOut(BaseModel):
    id: int
    user_id: int
    period: str
    limit_amount: int
    spent: int = Field(..., description="Tổng chi tiêu thực tế toàn bộ danh mục trong kỳ")


class GoalCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    icon: str = "🎯"
    target_amount: int = Field(..., gt=0)
    deadline: date | None = None


class GoalUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    icon: str | None = None
    target_amount: int | None = Field(default=None, gt=0)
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


class WalletOut(BaseModel):
    user_id: int
    balance: int = Field(..., description="Tính live từ tổng các giao dịch (thu - chi), không lưu riêng")


class WalletTopupRequest(BaseModel):
    amount: int = Field(..., gt=0, description="Số tiền nạp mock vào ví (VND)")


class WalletTransferToGoalRequest(BaseModel):
    goal_id: int
    amount: int = Field(..., gt=0)
    note: str | None = None


class WalletTransferToPersonRequest(BaseModel):
    recipient_name: str = Field(..., min_length=1, max_length=255)
    amount: int = Field(..., gt=0)
    note: str | None = None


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


# ---- Bank accounts (SePay sync) ----


class BankAccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    bank_name: str
    account_number_masked: str
    current_balance: int | None
    balance_source: BalanceSource | None
    connection_status: BankConnectionStatus
    last_synced_at: datetime | None
    created_at: datetime


class SepayAvailableAccountOut(BaseModel):
    """One bank account already added to the app's single SePay merchant account
    (from GET /v2/bank-accounts) that no FinMate user has linked yet."""

    sepay_bank_account_id: str
    bank_name: str
    account_number_masked: str
    account_holder_name: str | None = None


class BankAccountLinkRequest(BaseModel):
    sepay_bank_account_id: str = Field(..., min_length=1)


class BankHubLinkTokenOut(BaseModel):
    hosted_link_url: str
    expires_at: str | None = None


# ---- Auth ----


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=255)
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=200)


class LoginRequest(BaseModel):
    email: str = Field(..., description="Email")
    password: str


class AuthUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str | None
    phone: str | None
    avatar_url: str | None
    auth_provider: AuthProvider
    role: Role


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    email: str | None = Field(default=None, min_length=3, max_length=255)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6, max_length=200)


class ForgotPasswordRequest(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=255, description="Email")


class ResetPasswordRequest(BaseModel):
    challenge_id: int
    code: str = Field(..., pattern=r"^\d{6}$")
    new_password: str = Field(..., min_length=6, max_length=200)


class GoogleRegistrationRequest(BaseModel):
    credential: str = Field(..., min_length=20)


class EmailOtpRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=255)
    email: str = Field(..., min_length=3, max_length=255, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(..., min_length=6, max_length=200)


class OtpVerifyRequest(BaseModel):
    challenge_id: int
    code: str = Field(..., pattern=r"^\d{6}$")


class OtpChallengeOut(BaseModel):
    challenge_id: int
    destination_hint: str
    expires_in_seconds: int
    debug_otp: str | None = None


# ---- Admin ----


class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str | None
    role: Role
    status: AccountStatus
    created_at: datetime


class AdminUserStatusUpdate(BaseModel):
    status: AccountStatus


class AdminCategoryOut(BaseModel):
    id: int
    name: str
    icon: str
    color: str
    type: TxType
    is_default: bool
    tx_count: int = Field(..., description="Số giao dịch đang dùng danh mục này (toàn hệ thống)")
    user_id: None = Field(default=None, description="Luôn None — admin chỉ quản lý danh mục chung, không phải danh mục riêng")


class AdminCategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    icon: str = "📦"
    color: str = "#94a3b8"
    type: TxType


class AdminCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    icon: str | None = None
    color: str | None = None


class AgentLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    request_id: str | None = None
    request_type: str
    model: str
    tool_calls: str | None
    tokens: int | None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    cost_usd: float | None = None
    latency_ms: int | None
    status: AgentStatus
    error_message: str | None
    created_at: datetime


class ToolStatOut(BaseModel):
    tool_name: str
    call_count: int
    success_count: int
    success_rate: float = Field(..., description="% cuộc gọi thành công, 0-100")
    avg_duration_ms: float


class AdminAuditLogOut(BaseModel):
    id: int
    user_id: int | None
    user_email: str | None
    action: str
    old_value: str | None
    new_value: str | None
    source: str
    approval: ApprovalStatus
    result: str
    created_at: datetime


class AgentCallsByDay(BaseModel):
    day: str
    calls: int
    errors: int
    cost_usd: float = 0.0


class AdminStatsOut(BaseModel):
    total_users: int
    total_transactions: int
    total_agent_calls: int
    agent_calls_today: int
    tool_success_rate: float
    avg_latency_ms: float | None
    latency_p50_ms: int | None = Field(default=None, description="Latency trung vị")
    latency_p95_ms: int | None = None
    latency_p99_ms: int | None = None
    error_rate: float
    calls_by_day: list[AgentCallsByDay]
    api_status: str
    ai_model_status: str
    ai_model_name: str
    database_status: str
    cost_today_usd: float | None = Field(default=None, description="None nếu model hiện tại chưa có giá trong bảng giá")
    cost_total_usd: float | None = None
    feedback_up: int = 0
    feedback_down: int = 0
    feedback_rate: float = Field(default=0.0, description="% tin nhắn AI được đánh giá (up hoặc down), 0-100")


class DemoDataStatus(BaseModel):
    seeded: bool
    users: int
    transactions: int
    budgets: int
    goals: int


class DemoDataResult(BaseModel):
    users: int
    categories: int
    transactions: int
    budgets: int
    goals: int
    already_seeded: bool
    mock_users_seeded: int = 0
    mock_transactions: int = 0


# ---- Notifications ----


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: NotificationType
    title: str
    body: str
    severity: NotificationSeverity
    ref_type: str
    ref_id: int | None
    read_at: datetime | None
    created_at: datetime


# ---- CSV Import ----


class CsvImportRow(BaseModel):
    row_number: int
    tx_date: date | None
    description: str | None
    type: TxType | None
    amount: int | None
    category_name: str | None
    matched_category_id: int | None
    suggested_category_id: int | None = None
    suggestion_confidence: float | None = None
    note: str | None
    valid: bool
    error: str | None


class CsvImportPreview(BaseModel):
    total: int
    valid_count: int
    invalid_count: int
    rows: list[CsvImportRow]


class CsvImportConfirmRow(BaseModel):
    tx_date: date
    description: str = Field(..., min_length=1, max_length=500)
    type: TxType
    amount: int
    category_id: int | None = None
    note: str | None = None


class CsvImportConfirmRequest(BaseModel):
    rows: list[CsvImportConfirmRow] = Field(..., min_length=1, max_length=1000)


class CsvImportResult(BaseModel):
    imported: int
    recurring_detected: int = Field(
        default=0, description="Số mẫu giao dịch định kỳ mới phát hiện sau lần import này, chờ người dùng xác nhận"
    )


# ---- Recurring transactions ----


class RecurringTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    description: str
    category_id: int | None
    type: TxType
    amount: int
    frequency: RecurringFrequency
    occurrence_count: int
    last_transaction_date: date
    next_expected_date: date
    status: RecurringStatus
    created_at: datetime


# ---- OCR receipt scan ----


class OcrScanResult(BaseModel):
    description: str
    tx_date: date | None
    amount: int | None
    type: TxType
    suggested_category_id: int | None
    suggested_category_name: str | None
    confidence: float


class OcrConfirmRequest(BaseModel):
    tx_date: date
    description: str = Field(..., min_length=1, max_length=500)
    type: TxType
    amount: int = Field(..., gt=0)
    category_id: int | None = None
    note: str | None = None


# ---- AI usage (per-user) ----


class UsageByDay(BaseModel):
    day: str
    calls: int
    tokens: int


class UsageSummaryOut(BaseModel):
    period: str = Field(..., description='Tháng đang tính, "YYYY-MM"')
    model_name: str
    calls_this_month: int
    tokens_this_month: int
    calls_total: int
    tokens_total: int
    success_rate_this_month: float
    avg_latency_ms_this_month: float | None
    by_day: list[UsageByDay] = Field(..., description="Từng ngày trong tháng, từ ngày 1 tới hôm nay")
