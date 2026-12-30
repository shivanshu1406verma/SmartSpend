"""Account lifecycle operations scoped exclusively to the authenticated user."""
from fastapi import HTTPException
from sqlalchemy import select, delete
from app.models import User, Transaction, Budget, SavingsGoal, RecurringTransaction
from app.core.security import verify_password


def lock_account(db, user_id):
    # Share the same row lock for all financial writes and account operations.
    # Refresh any previously-read User after acquiring the PostgreSQL lock.
    user = db.scalar(select(User).where(User.id == user_id).with_for_update().execution_options(populate_existing=True))
    if user is None:
        raise HTTPException(401, "Please sign in again.")
    return user


def confirm_password(db, user_id, password):
    user = lock_account(db, user_id)
    if not verify_password(password, user.password_hash):
        raise HTTPException(403, "Current password is incorrect.")
    return user


def clear_financial_data(db, user_id):
    # Caller holds the account lock. Delete dependent transactions before
    # recurrence rules, and keep reference categories, users and sessions.
    counts = {}
    for name, model in (
        ("transactions", Transaction), ("budgets", Budget),
        ("savings_goals", SavingsGoal), ("recurring_transactions", RecurringTransaction),
    ):
        result = db.execute(delete(model).where(model.user_id == user_id))
        counts[name] = result.rowcount
    db.commit()
    return counts
