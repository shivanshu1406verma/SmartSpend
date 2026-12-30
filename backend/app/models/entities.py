from sqlalchemy import String, Integer, ForeignKey, Numeric, Date, DateTime, Boolean, Text, CheckConstraint, UniqueConstraint, Index, func
from sqlalchemy.orm import Mapped, mapped_column
from datetime import date, datetime
from decimal import Decimal
from app.database.session import Base
from app.core.time import now

class Timestamp:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now, server_default=func.now())

class User(Timestamp, Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(128))
    finance_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    type: Mapped[str] = mapped_column(String(7))
    __table_args__ = (CheckConstraint("type IN ('income','expense')"),)

class CustomCategory(Base):
    __tablename__ = "custom_categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    type: Mapped[str] = mapped_column(String(7))
    __table_args__ = (CheckConstraint("type IN ('income','expense')"), UniqueConstraint("user_id", "name", name="uq_custom_category_name"))

class PaymentMethod(Base):
    __tablename__ = "payment_methods"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40), unique=True)

class RecurringTransaction(Timestamp, Base):
    __tablename__ = "recurring_transactions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    custom_category_id: Mapped[int | None] = mapped_column(ForeignKey("custom_categories.id"))
    payment_method_id: Mapped[int] = mapped_column(ForeignKey("payment_methods.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(14,2))
    type: Mapped[str] = mapped_column(String(7))
    description: Mapped[str] = mapped_column(String(160))
    notes: Mapped[str | None] = mapped_column(Text)
    frequency: Mapped[str] = mapped_column(String(7))
    start_date: Mapped[date] = mapped_column(Date)
    next_due_date: Mapped[date] = mapped_column(Date, index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (CheckConstraint("amount > 0"), CheckConstraint("type IN ('income','expense')"),
        CheckConstraint("frequency IN ('daily','weekly','monthly','yearly')"),)

class Transaction(Timestamp, Base):
    __tablename__ = "transactions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    custom_category_id: Mapped[int | None] = mapped_column(ForeignKey("custom_categories.id"))
    payment_method_id: Mapped[int] = mapped_column(ForeignKey("payment_methods.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(14,2))
    type: Mapped[str] = mapped_column(String(7))
    description: Mapped[str] = mapped_column(String(160))
    transaction_date: Mapped[date] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)
    recurring_id: Mapped[int | None] = mapped_column(ForeignKey("recurring_transactions.id", ondelete="SET NULL"))
    occurrence_date: Mapped[date | None] = mapped_column(Date)
    __table_args__ = (CheckConstraint("amount > 0"), CheckConstraint("type IN ('income','expense')"),
        UniqueConstraint("recurring_id", "occurrence_date", name="uq_recurring_occurrence"),
        Index("ix_transaction_user_date", "user_id", "transaction_date"),
        Index("ix_transaction_user_category_date", "user_id", "category_id", "transaction_date"),
        Index("ix_transaction_user_type_date", "user_id", "type", "transaction_date"))

class Budget(Timestamp, Base):
    __tablename__ = "budgets"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"))
    custom_category_id: Mapped[int | None] = mapped_column(ForeignKey("custom_categories.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(14,2))
    month: Mapped[date] = mapped_column(Date)
    __table_args__ = (CheckConstraint("amount > 0"), UniqueConstraint("user_id","month","category_id",name="uq_budget_category_month"), UniqueConstraint("user_id","month","custom_category_id",name="uq_budget_custom_category_month"),)
Index("uq_budget_overall_month", Budget.user_id, Budget.month, unique=True,
    postgresql_where=Budget.category_id.is_(None) & Budget.custom_category_id.is_(None), sqlite_where=Budget.category_id.is_(None) & Budget.custom_category_id.is_(None))

class SavingsGoal(Timestamp, Base):
    __tablename__ = "savings_goals"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    target_amount: Mapped[Decimal] = mapped_column(Numeric(14,2))
    current_amount: Mapped[Decimal] = mapped_column(Numeric(14,2), default=Decimal("0"))
    target_date: Mapped[date] = mapped_column(Date)
    __table_args__ = (CheckConstraint("target_amount > 0"), CheckConstraint("current_amount >= 0"),)

class AuthSession(Base):
    __tablename__ = "auth_sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

class PasswordReset(Base):
    __tablename__ = "password_reset_tokens"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class SyncReceipt(Base):
    __tablename__ = "sync_receipts"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    payload_hash: Mapped[str] = mapped_column(String(64))
    transaction_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id", ondelete="SET NULL"))

class CreditCard(Timestamp, Base):
    __tablename__ = "credit_cards"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    outstanding: Mapped[Decimal] = mapped_column(Numeric(14,2))
    due_amount: Mapped[Decimal] = mapped_column(Numeric(14,2))
    due_date: Mapped[date] = mapped_column(Date)
    __table_args__ = (CheckConstraint("outstanding >= 0"), CheckConstraint("due_amount >= 0 AND due_amount <= outstanding"))
