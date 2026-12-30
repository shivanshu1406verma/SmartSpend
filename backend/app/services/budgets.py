from datetime import date
from calendar import monthrange
from decimal import Decimal
from sqlalchemy import select, func
from fastapi import HTTPException
from app.models import Budget, Transaction, Category
from app.schemas import BudgetRead

def month_end(month):
    return month.replace(day=monthrange(month.year,month.month)[1])

def validate_budget(db,data):
    if data.category_id is not None:
        c=db.get(Category,data.category_id)
        if not c or c.type != "expense":
            raise HTTPException(422,"Budgets must use an expense category.")

def budget_read(db,b):
    stmt=select(func.coalesce(func.sum(Transaction.amount),0)).where(Transaction.user_id==b.user_id,Transaction.type=="expense",Transaction.transaction_date>=b.month,Transaction.transaction_date<=month_end(b.month))
    if b.category_id is not None:
        stmt=stmt.where(Transaction.category_id==b.category_id)
    spent=Decimal(db.scalar(stmt))
    pct=float(spent/b.amount*100)
    return BudgetRead(id=b.id,category_id=b.category_id,month=b.month,amount=b.amount,category=db.get(Category,b.category_id).name if b.category_id else "Overall monthly budget",spent=spent,remaining=b.amount-spent,percentage=pct,status="exceeded" if pct>=100 else "warning" if pct>=80 else "on_track")

def get_budgets(db,user_id,month):
    return [budget_read(db,b) for b in db.scalars(select(Budget).where(Budget.user_id==user_id,Budget.month==month.replace(day=1)).order_by(Budget.category_id.asc().nulls_first())).all()]
