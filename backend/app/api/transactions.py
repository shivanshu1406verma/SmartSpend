from datetime import date
from hashlib import sha256
import json
from typing import Literal
from fastapi import APIRouter, Query, Response, HTTPException
from sqlalchemy import select
from app.api.dependencies import DB, CurrentUser, owned
from app.models import Transaction, Category, PaymentMethod, CustomCategory, SyncReceipt
from app.schemas import TransactionWrite, TransactionRead, TransactionsPage, ReferenceRead, CategoryRead, CategorySuggestionRequest, CategorySuggestionRead, SyncTransaction
from app.core.reference import PAYMENT_METHODS
from app.services.categories import suggest_category, public_category_id
from app.services.accounts import lock_account
from app.services.transactions import validate_reference, transaction_read, list_transactions

router = APIRouter()
@router.get("/reference",response_model=ReferenceRead)
def reference(db: DB,user: CurrentUser):
    standard = [CategoryRead.model_validate(c) for c in db.scalars(select(Category).order_by(Category.id))]
    custom = [CategoryRead(id=-c.id, name=c.name, type=c.type, user_id=c.user_id)
              for c in db.scalars(select(CustomCategory).where(CustomCategory.user_id == user.id).order_by(CustomCategory.id))]
    return {"categories":standard+custom,"payment_methods":db.scalars(select(PaymentMethod).where(PaymentMethod.name.in_(PAYMENT_METHODS)).order_by(PaymentMethod.id)).all()}

@router.get("/transactions",response_model=TransactionsPage)
def list_all(db: DB,user: CurrentUser,type: Literal["income","expense"]|None=None,category_id: int|None=None,start:date|None=None,end:date|None=None,search:str|None=Query(None,max_length=160),page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=100)):
    return list_transactions(db,user.id,page,page_size,type_=type,category_id=category_id,start=start,end=end,search=search)

@router.get("/income",response_model=TransactionsPage)
def list_income(db: DB,user: CurrentUser,category_id:int|None=None,start:date|None=None,end:date|None=None,search:str|None=Query(None,max_length=160),page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=100)):
    return list_transactions(db,user.id,page,page_size,type_="income",category_id=category_id,start=start,end=end,search=search)

@router.post("/transactions/suggest-category",response_model=CategorySuggestionRead)
def suggest(data:CategorySuggestionRequest,db:DB,user:CurrentUser):
    category, matched = suggest_category(db, data.description, data.type, user.id)
    return CategorySuggestionRead(category_id=public_category_id(category), category=category.name, matched=matched)

@router.post("/transactions",response_model=TransactionRead,status_code=201)
def create(data:TransactionWrite,db:DB,user:CurrentUser):
    lock_account(db,user.id)
    fields=validate_reference(db,data,user.id)
    row=Transaction(user_id=user.id,**fields)
    db.add(row)
    db.commit()
    return transaction_read(db,row)

@router.get("/transactions/{id}",response_model=TransactionRead)
def get_item(id:int,db:DB,user:CurrentUser):
    return transaction_read(db,owned(db,Transaction,user.id,id))

@router.put("/transactions/{id}",response_model=TransactionRead)
def update(id:int,data:TransactionWrite,db:DB,user:CurrentUser):
    lock_account(db,user.id)
    row=owned(db,Transaction,user.id,id)
    fields=validate_reference(db,data,user.id,previous_payment_method_id=row.payment_method_id)
    for k,v in fields.items():
        setattr(row,k,v)
    db.commit()
    return transaction_read(db,row)

@router.delete("/transactions/{id}",status_code=204)
def remove(id:int,db:DB,user:CurrentUser):
    lock_account(db,user.id)
    db.delete(owned(db,Transaction,user.id,id))
    db.commit()
    return Response(status_code=204)

# Dedicated endpoint for retryable writes. The receipt remains even if the
# original transaction is later deleted, preventing a retry from restoring it.

@router.post("/sync/transactions", response_model=TransactionRead, status_code=201)
def sync_transaction(data: SyncTransaction, db: DB, user: CurrentUser):
    account = lock_account(db, user.id)
    if data.account_id != account.id or data.finance_version != account.finance_version:
        raise HTTPException(409, "This draft belongs to a different account or cleared data. Discard it.")
    request_id = str(data.request_id)
    fields = data.model_dump(mode="json", exclude={"request_id", "account_id", "finance_version"})
    fingerprint = sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()
    receipt = db.get(SyncReceipt, (account.id, request_id))
    if receipt:
        if receipt.payload_hash != fingerprint or receipt.transaction_id is None:
            raise HTTPException(409, "This transaction request was already used or deleted.")
        return transaction_read(db, owned(db, Transaction, user.id, receipt.transaction_id))
    payload = TransactionWrite.model_validate(fields)
    row = Transaction(user_id=user.id, **validate_reference(db, payload, user.id))
    db.add(row)
    db.flush()
    db.add(SyncReceipt(user_id=user.id, request_id=request_id, payload_hash=fingerprint, transaction_id=row.id))
    db.commit()
    return transaction_read(db, row)
