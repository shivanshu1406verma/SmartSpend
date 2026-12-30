from datetime import date
from typing import Literal
from fastapi import APIRouter, Query, Response
from sqlalchemy import select
from app.api.dependencies import DB, CurrentUser, owned
from app.models import Transaction, Category, PaymentMethod
from app.schemas import TransactionWrite, TransactionRead, TransactionsPage, ReferenceRead
from app.services.transactions import validate_reference, transaction_read, list_transactions

router = APIRouter()
@router.get("/reference",response_model=ReferenceRead)
def reference(db: DB,user: CurrentUser):
    return {"categories":db.scalars(select(Category).order_by(Category.id)).all(),"payment_methods":db.scalars(select(PaymentMethod).order_by(PaymentMethod.id)).all()}

@router.get("/transactions",response_model=TransactionsPage)
def list_all(db: DB,user: CurrentUser,type: Literal["income","expense"]|None=None,category_id: int|None=None,start:date|None=None,end:date|None=None,search:str|None=Query(None,max_length=160),page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=100)):
    return list_transactions(db,user.id,page,page_size,type_=type,category_id=category_id,start=start,end=end,search=search)

@router.get("/income",response_model=TransactionsPage)
def list_income(db: DB,user: CurrentUser,category_id:int|None=None,start:date|None=None,end:date|None=None,search:str|None=Query(None,max_length=160),page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=100)):
    return list_transactions(db,user.id,page,page_size,type_="income",category_id=category_id,start=start,end=end,search=search)

@router.post("/transactions",response_model=TransactionRead,status_code=201)
def create(data:TransactionWrite,db:DB,user:CurrentUser):
    validate_reference(db,data)
    row=Transaction(user_id=user.id,**data.model_dump())
    db.add(row)
    db.commit()
    return transaction_read(db,row)

@router.get("/transactions/{id}",response_model=TransactionRead)
def get_item(id:int,db:DB,user:CurrentUser):
    return transaction_read(db,owned(db,Transaction,user.id,id))

@router.put("/transactions/{id}",response_model=TransactionRead)
def update(id:int,data:TransactionWrite,db:DB,user:CurrentUser):
    row=owned(db,Transaction,user.id,id)
    validate_reference(db,data)
    for k,v in data.model_dump().items():
        setattr(row,k,v)
    db.commit()
    return transaction_read(db,row)

@router.delete("/transactions/{id}",status_code=204)
def remove(id:int,db:DB,user:CurrentUser):
    db.delete(owned(db,Transaction,user.id,id))
    db.commit()
    return Response(status_code=204)

@router.post("/sample-data",status_code=201)
def sample(db:DB,user:CurrentUser):
    from app.services.sample_data import load_examples
    load_examples(db,user.id)
    return {"message":"Sample financial records added."}
