from __future__ import annotations

import enum
from datetime import date, datetime

from sqlalchemy import Enum as SqlEnum
from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from src.db.base import Base


class Role(enum.StrEnum):
    user = "user"
    admin = "admin"


class AccountStatus(enum.StrEnum):
    active = "active"
    locked = "locked"


class AuthProvider(enum.StrEnum):
    password = "password"
    google = "google"
    phone = "phone"


class OtpChannel(enum.StrEnum):
    email = "email"
    sms = "sms"


class OtpPurpose(enum.StrEnum):
    registration = "registration"
    password_reset = "password_reset"


class TxType(enum.StrEnum):
    chi = "chi"
    thu = "thu"


class TxStatus(enum.StrEnum):
    hoan_thanh = "hoan_thanh"
    cho_xu_ly = "cho_xu_ly"


class TxSource(enum.StrEnum):
    manual = "manual"
    csv_import = "csv_import"
    ocr = "ocr"
    ai_agent = "ai_agent"
    sepay = "sepay"


class ChatRole(enum.StrEnum):
    user = "user"
    ai = "ai"


class ApprovalStatus(enum.StrEnum):
    approved = "approved"
    rejected = "rejected"
    pending = "pending"


class ActionSource(enum.StrEnum):
    user = "user"
    admin = "admin"
    ai_agent = "ai_agent"


class AgentStatus(enum.StrEnum):
    success = "success"
    error = "error"


class NotificationType(enum.StrEnum):
    budget_warning = "budget_warning"
    budget_exceeded = "budget_exceeded"
    goal_milestone = "goal_milestone"
    goal_completed = "goal_completed"
    spending_pattern_alert = "spending_pattern_alert"
    payday_spending_spike = "payday_spending_spike"
    small_purchase_streak = "small_purchase_streak"


class NotificationSeverity(enum.StrEnum):
    info = "info"
    warning = "warning"
    danger = "danger"


class RecurringFrequency(enum.StrEnum):
    monthly = "monthly"
    quarterly = "quarterly"
    yearly = "yearly"


class RecurringStatus(enum.StrEnum):
    pending_confirmation = "pending_confirmation"
    confirmed = "confirmed"
    dismissed = "dismissed"


class BankProvider(enum.StrEnum):
    sepay = "sepay"
    sepay_bankhub = "sepay_bankhub"


class BankConnectionStatus(enum.StrEnum):
    connected = "connected"
    disconnected = "disconnected"
    error = "error"


class BalanceSource(enum.StrEnum):
    real = "real"
    estimated = "estimated"


class ClassificationStatus(enum.StrEnum):
    """Outcome of auto-categorization for one bank-synced transaction — distinct
    from TxStatus (which tracks whether the money has settled, not whether it's
    been sorted into a category)."""

    classified = "classified"
    needs_review = "needs_review"
    failed = "failed"
    skipped = "skipped"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str | None] = mapped_column(String(255), unique=True, index=True, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), unique=True, index=True, default=None)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    auth_provider: Mapped[AuthProvider] = mapped_column(SqlEnum(AuthProvider), default=AuthProvider.password)
    provider_user_id: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    email_verified: Mapped[bool] = mapped_column(default=False)
    phone_verified: Mapped[bool] = mapped_column(default=False)
    role: Mapped[Role] = mapped_column(SqlEnum(Role), default=Role.user)
    status: Mapped[AccountStatus] = mapped_column(SqlEnum(AccountStatus), default=AccountStatus.active)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # SePay Bank Hub company xid for this user (src/services/bankhub_client.py) — created
    # lazily on their first self-service bank link, never eagerly at signup.
    bankhub_company_xid: Mapped[str | None] = mapped_column(String(64), unique=True, default=None)

    transactions: Mapped[list[Transaction]] = relationship(back_populates="user", cascade="all, delete-orphan")
    budgets: Mapped[list[Budget]] = relationship(back_populates="user", cascade="all, delete-orphan")
    goals: Mapped[list[Goal]] = relationship(back_populates="user", cascade="all, delete-orphan")
    chat_messages: Mapped[list[ChatMessage]] = relationship(back_populates="user", cascade="all, delete-orphan")
    notifications: Mapped[list[Notification]] = relationship(back_populates="user", cascade="all, delete-orphan")
    bank_accounts: Mapped[list[BankAccount]] = relationship(back_populates="user", cascade="all, delete-orphan")


class OtpChallenge(Base):
    __tablename__ = "otp_challenges"

    id: Mapped[int] = mapped_column(primary_key=True)
    channel: Mapped[OtpChannel] = mapped_column(SqlEnum(OtpChannel))
    purpose: Mapped[OtpPurpose] = mapped_column(SqlEnum(OtpPurpose), default=OtpPurpose.registration)
    destination: Mapped[str] = mapped_column(String(255), index=True)
    code_hash: Mapped[str] = mapped_column(String(255))
    pending_name: Mapped[str] = mapped_column(String(255))
    pending_password_hash: Mapped[str | None] = mapped_column(String(255), default=None)
    provider_user_id: Mapped[str | None] = mapped_column(String(255), default=None)
    attempts: Mapped[int] = mapped_column(default=0)
    expires_at: Mapped[datetime] = mapped_column()
    consumed_at: Mapped[datetime | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)


class Category(Base):
    """`user_id` NULL = global/system category (admin-managed, visible to everyone).
    `user_id` set = personal category, visible only to that user — created either by
    the user themselves or proposed by the AI agent (HITL). Uniqueness is enforced by
    the two partial indexes below rather than one flat (name, type) constraint, since
    two different users (or a user and the global set) are allowed to reuse the same
    category name."""

    __tablename__ = "categories"
    __table_args__ = (
        Index(
            "uq_category_global_name_type", "name", "type", unique=True,
            sqlite_where=text("user_id IS NULL"), postgresql_where=text("user_id IS NULL"),
        ),
        Index(
            "uq_category_personal_user_name_type", "user_id", "name", "type", unique=True,
            sqlite_where=text("user_id IS NOT NULL"), postgresql_where=text("user_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, default=None)
    name: Mapped[str] = mapped_column(String(100))
    icon: Mapped[str] = mapped_column(String(16), default="")
    color: Mapped[str] = mapped_column(String(16), default="#94a3b8")
    type: Mapped[TxType] = mapped_column(SqlEnum(TxType))
    is_default: Mapped[bool] = mapped_column(default=True)

    transactions: Mapped[list[Transaction]] = relationship(back_populates="category")
    budgets: Mapped[list[Budget]] = relationship(back_populates="category")


class BankAccount(Base):
    """A bank account linked for automatic transaction sync via a payment gateway
    (currently SePay — see src/api/sepay.py webhook + src/services/bank_sync.py).
    One SePay merchant account (SEPAY_API_TOKEN) backs the whole app;
    `sepay_bank_account_id` is the id SePay assigns that bank account (from
    GET /v2/bank-accounts), used to route an incoming webhook to the right
    FinMate user. `account_number_hash` is an HMAC of the full account number
    (never stored in the clear) used as a fallback matcher when a webhook's
    `accountNumber` needs to be looked up directly. `current_balance` is the
    balance SePay/the bank reported for THIS account — independent of the
    app-wide wallet balance, which stays computed live from `transactions`
    (see src/services/wallet.py) and is unaffected by this table."""

    __tablename__ = "bank_accounts"
    __table_args__ = (
        UniqueConstraint("provider", "sepay_bank_account_id", name="uq_bank_account_provider_sepay_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider: Mapped[BankProvider] = mapped_column(SqlEnum(BankProvider), default=BankProvider.sepay)
    bank_name: Mapped[str] = mapped_column(String(100))
    account_number_masked: Mapped[str] = mapped_column(String(30))
    account_number_hash: Mapped[str] = mapped_column(String(64), index=True)
    sepay_bank_account_id: Mapped[str] = mapped_column(String(64))
    current_balance: Mapped[int | None] = mapped_column(default=None)
    balance_source: Mapped[BalanceSource | None] = mapped_column(SqlEnum(BalanceSource), default=None)
    connection_status: Mapped[BankConnectionStatus] = mapped_column(
        SqlEnum(BankConnectionStatus), default=BankConnectionStatus.connected
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    user: Mapped[User] = relationship(back_populates="bank_accounts")
    transactions: Mapped[list[Transaction]] = relationship(back_populates="bank_account")


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        # Allows NULL freely (manual/csv/ocr/ai_agent transactions never set
        # external_transaction_id) while still stopping the same provider transaction
        # id from being inserted twice — same partial-unique-index pattern as
        # Category's global/personal split above.
        Index(
            "uq_transaction_source_external_id", "source", "external_transaction_id", unique=True,
            sqlite_where=text("external_transaction_id IS NOT NULL"),
            postgresql_where=text("external_transaction_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"))
    bank_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("bank_accounts.id", ondelete="SET NULL"), index=True, default=None
    )
    tx_date: Mapped[date] = mapped_column(index=True)
    description: Mapped[str] = mapped_column(String(500))
    type: Mapped[TxType] = mapped_column(SqlEnum(TxType))
    amount: Mapped[int] = mapped_column()  # whole VND (đồng); negative = expense, positive = income
    payment_method: Mapped[str | None] = mapped_column(String(50), default=None)
    note: Mapped[str | None] = mapped_column(Text, default=None)
    status: Mapped[TxStatus] = mapped_column(SqlEnum(TxStatus), default=TxStatus.hoan_thanh)
    source: Mapped[TxSource] = mapped_column(SqlEnum(TxSource), default=TxSource.manual)
    # The following are only ever set for source=sepay (bank-synced) transactions.
    external_transaction_id: Mapped[str | None] = mapped_column(String(100), default=None)
    reference_code: Mapped[str | None] = mapped_column(String(100), default=None)
    classification_confidence: Mapped[float | None] = mapped_column(default=None)
    classification_status: Mapped[ClassificationStatus | None] = mapped_column(
        SqlEnum(ClassificationStatus), default=None
    )
    # Sanitized copy of the provider payload for reconciliation — never includes the
    # webhook's own auth header/signature (stripped before storing, see src/api/sepay.py).
    raw_payload: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    user: Mapped[User] = relationship(back_populates="transactions")
    category: Mapped[Category | None] = relationship(back_populates="transactions")
    bank_account: Mapped[BankAccount | None] = relationship(back_populates="transactions")


class Budget(Base):
    __tablename__ = "budgets"
    __table_args__ = (UniqueConstraint("user_id", "category_id", "period", name="uq_budget_user_cat_period"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"))
    period: Mapped[str] = mapped_column(String(7))  # "YYYY-MM"
    limit_amount: Mapped[int] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    user: Mapped[User] = relationship(back_populates="budgets")
    category: Mapped[Category] = relationship(back_populates="budgets")


class OverallBudget(Base):
    """A total spending cap for one month, independent of any per-category Budget —
    tracks the user's whole month, not a single category."""

    __tablename__ = "overall_budgets"
    __table_args__ = (UniqueConstraint("user_id", "period", name="uq_overall_budget_user_period"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    period: Mapped[str] = mapped_column(String(7))  # "YYYY-MM"
    limit_amount: Mapped[int] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    user: Mapped[User] = relationship()


class Goal(Base):
    __tablename__ = "goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    icon: Mapped[str] = mapped_column(String(16), default="🎯")
    target_amount: Mapped[int] = mapped_column()
    saved_amount: Mapped[int] = mapped_column(default=0)
    deadline: Mapped[date | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    user: Mapped[User] = relationship(back_populates="goals")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[ChatRole] = mapped_column(SqlEnum(ChatRole))
    content: Mapped[str] = mapped_column(Text)
    # Set on an AI message that created a pending HITL proposal, so the "Xem đề xuất"
    # button can be re-shown after the chat history is reloaded (e.g. after navigating
    # away and back), not just for the live in-session response.
    proposal_id: Mapped[int | None] = mapped_column(ForeignKey("audit_logs.id", ondelete="SET NULL"), default=None)
    # Thumbs up/down on an AI message, set by the user who received it — "up"/"down"/None
    # (unrated). Powers the admin Quality metric (feedback rate), a proxy for perceived
    # answer quality since there's no automated hallucination/faithfulness check.
    feedback: Mapped[str | None] = mapped_column(String(4), default=None)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)

    user: Mapped[User] = relationship(back_populates="chat_messages")


class AgentLog(Base):
    """Per-invocation trace of the LangGraph agent — powers the admin 'Agent Logs' view."""

    __tablename__ = "agent_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Correlation id from the HTTP request that produced this log row (see
    # src/services/request_context.py + main.py's middleware) — lets an admin match a
    # log line in the server console back to the exact request that emitted it.
    request_id: Mapped[str | None] = mapped_column(String(32), index=True, default=None)
    request_type: Mapped[str] = mapped_column(String(100))
    model: Mapped[str] = mapped_column(String(100))
    tool_calls: Mapped[str | None] = mapped_column(Text, default=None)
    tokens: Mapped[int | None] = mapped_column(default=None)
    prompt_tokens: Mapped[int | None] = mapped_column(default=None)
    completion_tokens: Mapped[int | None] = mapped_column(default=None)
    # USD, computed from prompt/completion tokens against a static per-model price table
    # (src/services/cost.py) — None when the model isn't in that table, never guessed.
    cost_usd: Mapped[float | None] = mapped_column(default=None)
    latency_ms: Mapped[int | None] = mapped_column(default=None)
    status: Mapped[AgentStatus] = mapped_column(SqlEnum(AgentStatus), default=AgentStatus.success)
    error_message: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)

    tool_call_details: Mapped[list[AgentToolCall]] = relationship(
        back_populates="agent_log", cascade="all, delete-orphan"
    )


class AgentToolCall(Base):
    """One tool invocation within an AgentLog turn — real per-tool latency and
    success/failure captured via a LangChain callback (src/services/tool_tracking.py),
    not guessed from the tool's return text. Powers per-tool reliability stats in admin
    that a single flat AgentLog.tool_calls string can't answer (e.g. 'which tool fails
    most often', 'which tool is slowest')."""

    __tablename__ = "agent_tool_calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    agent_log_id: Mapped[int] = mapped_column(ForeignKey("agent_logs.id", ondelete="CASCADE"), index=True)
    tool_name: Mapped[str] = mapped_column(String(100), index=True)
    duration_ms: Mapped[int] = mapped_column()
    success: Mapped[bool] = mapped_column()
    error_message: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)

    agent_log: Mapped[AgentLog] = relationship(back_populates="tool_call_details")


class AuditLog(Base):
    """Record of any state-changing action (user, admin, or AI-proposed-then-approved)."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(255))
    old_value: Mapped[str | None] = mapped_column(Text, default=None)
    new_value: Mapped[str | None] = mapped_column(Text, default=None)
    source: Mapped[ActionSource] = mapped_column(SqlEnum(ActionSource), default=ActionSource.user)
    approval: Mapped[ApprovalStatus] = mapped_column(SqlEnum(ApprovalStatus), default=ApprovalStatus.approved)
    result: Mapped[str] = mapped_column(String(50), default="success")
    # JSON string describing the concrete write to apply on approval, e.g.
    # {"type": "update_budget", "category_id": 1, "period": "2025-08", "new_limit_amount": 300000}
    # Only set for pending AI-proposed actions (source=ai_agent, approval=pending).
    action_payload: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)


class Notification(Base):
    """Write-triggered proactive nudge (e.g. a budget crossing 90%/100%, a goal
    hitting a milestone) — created by src/services/notifications.py right after
    the transaction/contribution that caused it, not on a schedule."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    type: Mapped[NotificationType] = mapped_column(SqlEnum(NotificationType))
    title: Mapped[str] = mapped_column(String(255))
    body: Mapped[str] = mapped_column(Text)
    severity: Mapped[NotificationSeverity] = mapped_column(SqlEnum(NotificationSeverity), default=NotificationSeverity.info)
    ref_type: Mapped[str] = mapped_column(String(50))  # "budget" | "goal"
    ref_id: Mapped[int | None] = mapped_column(default=None)
    read_at: Mapped[datetime | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)

    user: Mapped[User] = relationship(back_populates="notifications")


class RecurringTransaction(Base):
    """A detected repeating spend/income pattern — created by
    src/services/recurring.py after a CSV/Excel import, by grouping the user's
    transactions on (type, normalized description) and checking whether the gaps
    between occurrences are consistent with a monthly/quarterly/yearly cadence. Starts
    as pending_confirmation; the user confirms or dismisses it (HITL, same principle as
    propose_* tools — detection never silently creates anything the user didn't see)."""

    __tablename__ = "recurring_transactions"
    __table_args__ = (UniqueConstraint("user_id", "normalized_key", name="uq_recurring_user_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # Grouping key transactions were matched on (type + normalized description) — not
    # shown to the user, used only to avoid re-proposing the same pattern twice.
    normalized_key: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(String(500))
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), default=None)
    type: Mapped[TxType] = mapped_column(SqlEnum(TxType))
    amount: Mapped[int] = mapped_column()
    frequency: Mapped[RecurringFrequency] = mapped_column(SqlEnum(RecurringFrequency))
    occurrence_count: Mapped[int] = mapped_column()
    last_transaction_date: Mapped[date] = mapped_column()
    next_expected_date: Mapped[date] = mapped_column()
    status: Mapped[RecurringStatus] = mapped_column(SqlEnum(RecurringStatus), default=RecurringStatus.pending_confirmation)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)

    user: Mapped[User] = relationship()
    category: Mapped[Category | None] = relationship()
