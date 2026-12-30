from fastapi import APIRouter,Response,HTTPException
from sqlalchemy import select
from app.api.dependencies import DB,CurrentUser,owned
from app.models import RecurringTransaction
from app.services.accounts import lock_account
from app.schemas import RecurringWrite,RecurringRead
from app.services.transactions import recurring_read,validate_reference
from app.services.recurring import process_due

router=APIRouter()
@router.get("/recurring",response_model=list[RecurringRead])
def list_rules(db:DB,user:CurrentUser):
    return [recurring_read(db,r) for r in db.scalars(select(RecurringTransaction).where(RecurringTransaction.user_id==user.id).order_by(RecurringTransaction.next_due_date)).all()]

@router.post("/recurring",response_model=RecurringRead,status_code=201)
def create_rule(data:RecurringWrite,db:DB,user:CurrentUser):
    lock_account(db,user.id)
    fields=validate_reference(db,data,user.id)
    rule=RecurringTransaction(user_id=user.id,next_due_date=data.start_date,**fields)
    db.add(rule)
    db.commit()
    return recurring_read(db,rule)

@router.put("/recurring/{id}",response_model=RecurringRead)
def update_rule(id:int,data:RecurringWrite,db:DB,user:CurrentUser):
    lock_account(db,user.id)
    row=owned(db,RecurringTransaction,user.id,id)
    fields=validate_reference(db,data,user.id,previous_payment_method_id=row.payment_method_id)
    # Schedule changes can only apply from the current next due date forward.
    if data.start_date!=row.start_date:
        if data.start_date<row.next_due_date:
            raise HTTPException(422,"New start date cannot precede the next scheduled occurrence.")
        row.next_due_date=data.start_date
    for k,v in fields.items(): setattr(row,k,v)
    db.commit()
    return recurring_read(db,row)

@router.delete("/recurring/{id}",status_code=204)
def delete_rule(id:int,db:DB,user:CurrentUser):
    lock_account(db,user.id)
    db.delete(owned(db,RecurringTransaction,user.id,id))
    db.commit()
    return Response(status_code=204)

@router.post("/recurring/process")
def process(db:DB,user:CurrentUser):
    return {"created":process_due(db,user.id)}
