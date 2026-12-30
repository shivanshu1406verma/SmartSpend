from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator
from app.core.time import today

Money = Annotated[Decimal, Field(gt=0,max_digits=14,decimal_places=2)]
NonnegativeMoney = Annotated[Decimal, Field(ge=0,max_digits=14,decimal_places=2)]
Text100 = Annotated[str, Field(min_length=1,max_length=100)]
Kind = Literal["expense","income"]
Frequency = Literal["daily","weekly","monthly","yearly"]

class Schema(BaseModel):
    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True, extra="forbid")

class PasswordSchema(BaseModel):
    password: str = Field(min_length=8, max_length=72)
    @field_validator("password")
    @classmethod
    def bytes_limit(cls, value):
        if len(value.encode()) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes.")
        return value

class Register(PasswordSchema):
    name: Text100
    email: EmailStr

class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1,max_length=72)

class Forgot(Schema):
    email: EmailStr

class Reset(PasswordSchema):
    token: str = Field(min_length=32,max_length=256)

class ChangePassword(PasswordSchema):
    current_password: str = Field(min_length=1,max_length=72)

class ClearFinancialData(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: SecretStr = Field(min_length=1, max_length=72)
    confirmation: Literal["CLEAR"]

class DeleteAccount(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: SecretStr = Field(min_length=1, max_length=72)
    confirmation: Literal["DELETE"]

class CategorySuggestionRequest(Schema):
    description: str = Field(min_length=1, max_length=160)
    type: Kind

class CategorySuggestionRead(Schema):
    category_id: int
    category: str
    matched: bool

class UserRead(Schema):
    id: int
    name: str
    email: EmailStr
    finance_version: int = 0

class ProfileUpdate(Schema):
    name: Text100
    email: EmailStr
    current_password: str | None = Field(default=None,max_length=72)

class CategoryRead(Schema):
    id: int
    user_id: int | None = None
    name: str
    type: Kind

class PaymentRead(Schema):
    id: int
    name: str

class ReferenceRead(Schema):
    categories: list[CategoryRead]
    payment_methods: list[PaymentRead]

class EntryFields(Schema):
    amount: Money
    type: Kind
    category_id: int | None = None
    payment_method_id: int = Field(gt=0)
    description: str = Field(min_length=1,max_length=160)
    notes: str | None = Field(default=None,max_length=2000)

class TransactionWrite(EntryFields):
    transaction_date: date
    @field_validator("transaction_date")
    @classmethod
    def not_future(cls, value):
        if value > today():
            raise ValueError("Transaction date cannot be in the future.")
        return value

class TransactionRead(TransactionWrite):
    id: int
    category_id: int
    category: str
    payment_method: str
    recurring_id: int | None = None

class SyncTransaction(TransactionWrite):
    request_id: UUID
    account_id: int
    finance_version: int

class CustomCategoryWrite(Schema):
    name: str = Field(min_length=1, max_length=80)
    type: Kind

class CreditCardWrite(Schema):
    name: Text100
    outstanding: NonnegativeMoney
    due_amount: NonnegativeMoney
    due_date: date

class CreditCardRead(CreditCardWrite):
    id: int

class TransactionsPage(Schema):
    items: list[TransactionRead]
    total: int
    page: int
    page_size: int

class BudgetWrite(Schema):
    category_id: int | None = None
    amount: Money
    month: date
    @field_validator("month")
    @classmethod
    def first_day(cls, value):
        return value.replace(day=1)

class BudgetRead(BudgetWrite):
    id: int
    category: str
    spent: Decimal
    remaining: Decimal
    percentage: float
    status: Literal["on_track","warning","exceeded"]

class GoalWrite(Schema):
    name: Text100
    target_amount: Money
    current_amount: NonnegativeMoney = Decimal("0")
    target_date: date

class GoalRead(GoalWrite):
    id: int
    percentage: float

class RecurringWrite(EntryFields):
    frequency: Frequency
    start_date: date
    active: bool = True

class RecurringRead(RecurringWrite):
    id: int
    category_id: int
    category: str
    payment_method: str
    next_due_date: date

class Bucket(Schema):
    name: str
    amount: Decimal

class MonthPoint(Schema):
    month: str
    income: Decimal
    expense: Decimal

class Insight(Schema):
    title: str
    message: str
    level: Literal["info","positive","warning"]

class AnalyticsRead(Schema):
    start: date
    end: date
    income: Decimal
    expenses: Decimal
    balance: Decimal
    total_savings: Decimal
    savings_rate: float
    avg_daily_spending: Decimal
    highest_category: str | None
    current_month_expenses: Decimal
    comparison_start: date
    comparison_end: date
    previous_expenses: Decimal
    month_over_month: float | None
    categories: list[Bucket]
    income_sources: list[Bucket]
    monthly: list[MonthPoint]
    daily: list[MonthPoint]
    budgets: list[BudgetRead]
    budget_limit: Decimal
    budget_spent: Decimal
    budget_utilization: float
    recent: list[TransactionRead]
    insights: list[Insight]
