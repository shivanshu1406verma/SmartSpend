from fastapi import HTTPException
from sqlalchemy import select, func, or_
from app.models import Category, PaymentMethod, Transaction
from app.schemas import TransactionRead, RecurringRead
from app.core.reference import PAYMENT_METHODS
from app.services.categories import suggest_category

def validate_reference(db, data, previous_payment_method_id=None):
    # Missing category means the caller wants the deterministic suggestion.
    if data.category_id is None:
        category, _ = suggest_category(db, data.description, data.type)
    else:
        category = db.get(Category, data.category_id)
    if not category or category.type != data.type:
        raise HTTPException(422,"Select a category matching the transaction type.")
    payment = db.get(PaymentMethod, data.payment_method_id)
    if not payment:
        raise HTTPException(422,"Unknown payment method.")
    # Never rewrite legacy financial history. An edit may retain its existing
    # retired method, but may not assign a retired method to another record.
    if payment.name not in PAYMENT_METHODS and payment.id != previous_payment_method_id:
        raise HTTPException(422,"Select UPI, Cash or Credit Card.")
    return {**data.model_dump(), "category_id": category.id}

def transaction_read(db, row):
    return TransactionRead(
        **{c:getattr(row,c) for c in ("id","category_id","payment_method_id","amount","type","description","transaction_date","notes","recurring_id")},
        category=db.get(Category,row.category_id).name, payment_method=db.get(PaymentMethod,row.payment_method_id).name)

def recurring_read(db,row):
    return RecurringRead(
        **{c:getattr(row,c) for c in ("id","category_id","payment_method_id","amount","type","description","notes","start_date","next_due_date","frequency","active")},
        category=db.get(Category,row.category_id).name,payment_method=db.get(PaymentMethod,row.payment_method_id).name)

def transaction_query(user_id, type_=None, category_id=None, start=None, end=None, search=None):
    stmt = select(Transaction).where(Transaction.user_id == user_id)
    if type_: stmt = stmt.where(Transaction.type == type_)
    if category_id: stmt = stmt.where(Transaction.category_id == category_id)
    if start: stmt = stmt.where(Transaction.transaction_date >= start)
    if end: stmt = stmt.where(Transaction.transaction_date <= end)
    if start and end and start > end:
        raise HTTPException(422,"Start date must precede end date.")
    if search:
        stmt = stmt.where(or_(Transaction.description.icontains(search,autoescape=True),Transaction.notes.icontains(search,autoescape=True)))
    return stmt

def list_transactions(db,user_id,page,page_size,**filters):
    stmt = transaction_query(user_id,**filters)
    count = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Transaction.transaction_date.desc(),Transaction.id.desc()).offset((page-1)*page_size).limit(page_size)).all()
    return {"items":[transaction_read(db,row) for row in rows],"total":count,"page":page,"page_size":page_size}
