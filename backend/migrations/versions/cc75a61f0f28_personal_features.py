"""Add owned categories, card statements and retry receipts without removing records."""
from alembic import op
import sqlalchemy as sa

revision = "cc75a61f0f28"
down_revision = "6db8d5b4e9e5"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("users", sa.Column("finance_version", sa.Integer(), nullable=False, server_default="0"))
    op.create_table("custom_categories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("type", sa.String(7), nullable=False),
        sa.CheckConstraint("type IN ('income','expense')"),
        sa.UniqueConstraint("user_id", "name", name="uq_custom_category_name"))
    op.create_index("ix_custom_categories_user_id", "custom_categories", ["user_id"])
    for table in ("transactions", "recurring_transactions", "budgets"):
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("custom_category_id", sa.Integer(), nullable=True))
            batch.create_foreign_key("fk_" + table + "_custom_category", "custom_categories", ["custom_category_id"], ["id"])
    op.drop_index("uq_budget_overall_month", table_name="budgets")
    op.create_index("uq_budget_overall_month", "budgets", ["user_id", "month"], unique=True,
        postgresql_where=sa.text("category_id IS NULL AND custom_category_id IS NULL"),
        sqlite_where=sa.text("category_id IS NULL AND custom_category_id IS NULL"))
    with op.batch_alter_table("budgets") as batch:
        batch.create_unique_constraint("uq_budget_custom_category_month", ["user_id", "month", "custom_category_id"])
    op.create_table("sync_receipts",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("request_id", sa.String(36), primary_key=True),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("transaction_id", sa.Integer(), sa.ForeignKey("transactions.id", ondelete="SET NULL")))
    op.create_table("credit_cards",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("outstanding", sa.Numeric(14,2), nullable=False),
        sa.Column("due_amount", sa.Numeric(14,2), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("outstanding >= 0"),
        sa.CheckConstraint("due_amount >= 0 AND due_amount <= outstanding"))
    op.create_index("ix_credit_cards_user_id", "credit_cards", ["user_id"])

def downgrade():
    # A pre-upgrade backend does not understand private categories. Never
    # silently delete customers' categories or card balances on rollback.
    raise RuntimeError("Unsafe downgrade: restore a verified pre-upgrade backup instead.")
