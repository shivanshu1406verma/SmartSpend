from datetime import date
from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.api.dependencies import DB,CurrentUser,owned
from app.models import Budget,SavingsGoal
from app.schemas import BudgetWrite,BudgetRead,GoalRead,GoalWrite
from app.services.budgets import get_budgets,budget_read,validate_budget
from app.core.time import today
from app.services.accounts import lock_account

router=APIRouter()

def commit_budget(db):
    try: db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,"A budget for this month and category already exists.")

@router.get("/budgets",response_model=list[BudgetRead])
def budgets(db:DB,user:CurrentUser,month:date|None=None):
    return get_budgets(db,user.id,month or today())

@router.post("/budgets",response_model=BudgetRead,status_code=201)
def add_budget(data:BudgetWrite,db:DB,user:CurrentUser):
    lock_account(db,user.id)
    fields=validate_budget(db,data,user.id)
    b=Budget(user_id=user.id,**fields)
    db.add(b)
    commit_budget(db)
    return budget_read(db,b)

@router.put("/budgets/{id}",response_model=BudgetRead)
def update_budget(id:int,data:BudgetWrite,db:DB,user:CurrentUser):
    lock_account(db,user.id)
    b=owned(db,Budget,user.id,id)
    fields=validate_budget(db,data,user.id)
    for k,v in fields.items(): setattr(b,k,v)
    commit_budget(db)
    return budget_read(db,b)

@router.delete("/budgets/{id}",status_code=204)
def delete_budget(id:int,db:DB,user:CurrentUser):
    lock_account(db,user.id)
    db.delete(owned(db,Budget,user.id,id))
    db.commit()
    return Response(status_code=204)

def goal_read(g):
    return GoalRead(id=g.id,name=g.name,target_amount=g.target_amount,current_amount=g.current_amount,target_date=g.target_date,percentage=float(g.current_amount/g.target_amount*100))

@router.get("/goals",response_model=list[GoalRead])
def goals(db:DB,user:CurrentUser):
    return [goal_read(g) for g in db.scalars(select(SavingsGoal).where(SavingsGoal.user_id==user.id).order_by(SavingsGoal.target_date)).all()]

@router.post("/goals",response_model=GoalRead,status_code=201)
def add_goal(data:GoalWrite,db:DB,user:CurrentUser):
    lock_account(db,user.id)
    g=SavingsGoal(user_id=user.id,**data.model_dump())
    db.add(g)
    db.commit()
    return goal_read(g)

@router.put("/goals/{id}",response_model=GoalRead)
def update_goal(id:int,data:GoalWrite,db:DB,user:CurrentUser):
    lock_account(db,user.id)
    g=owned(db,SavingsGoal,user.id,id)
    for k,v in data.model_dump().items(): setattr(g,k,v)
    db.commit()
    return goal_read(g)

@router.delete("/goals/{id}",status_code=204)
def delete_goal(id:int,db:DB,user:CurrentUser):
    lock_account(db,user.id)
    db.delete(owned(db,SavingsGoal,user.id,id))
    db.commit()
    return Response(status_code=204)
