"""Account-owned categories and manually maintained card statement balances."""
from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select, func
from app.api.dependencies import DB, CurrentUser, owned
from app.models import Category, CustomCategory, Transaction, Budget, RecurringTransaction, CreditCard
from app.schemas import CustomCategoryWrite, CategoryRead, CreditCardWrite, CreditCardRead
from app.services.accounts import lock_account

router = APIRouter()

def check_name(db, user_id, name, exclude=None):
    if db.scalar(select(Category.id).where(func.lower(Category.name) == name.lower())):
        raise HTTPException(409, "A standard category with this name already exists.")
    stmt = select(CustomCategory.id).where(CustomCategory.user_id == user_id, func.lower(CustomCategory.name) == name.lower())
    if exclude is not None:
        stmt = stmt.where(CustomCategory.id != exclude)
    if db.scalar(stmt.limit(1)):
        raise HTTPException(409, "A category with this name already exists.")

def read_category(row):
    return CategoryRead(id=-row.id, name=row.name, type=row.type, user_id=row.user_id)

@router.post("/categories", response_model=CategoryRead, status_code=201)
def create_category(data: CustomCategoryWrite, db: DB, user: CurrentUser):
    lock_account(db, user.id)
    check_name(db, user.id, data.name)
    row = CustomCategory(user_id=user.id, **data.model_dump())
    db.add(row)
    db.commit()
    return read_category(row)

def category_in_use(db, id):
    return any(db.scalar(select(model.id).where(model.custom_category_id == id).limit(1)) is not None
               for model in (Transaction, Budget, RecurringTransaction))

@router.put("/categories/{id}", response_model=CategoryRead)
def rename_category(id: int, data: CustomCategoryWrite, db: DB, user: CurrentUser):
    lock_account(db, user.id)
    row = owned(db, CustomCategory, user.id, -id)
    check_name(db, user.id, data.name, row.id)
    if row.type != data.type and category_in_use(db, row.id):
        raise HTTPException(409, "Cannot change the type of a category used in financial records.")
    row.name, row.type = data.name, data.type
    db.commit()
    return read_category(row)

@router.delete("/categories/{id}", status_code=204)
def delete_category(id: int, db: DB, user: CurrentUser):
    lock_account(db, user.id)
    row = owned(db, CustomCategory, user.id, -id)
    if category_in_use(db, row.id):
        raise HTTPException(409, "This category is in use. Reassign its transactions, budgets and schedules first.")
    db.delete(row)
    db.commit()
    return Response(status_code=204)

@router.get("/credit-cards", response_model=list[CreditCardRead])
def cards(db: DB, user: CurrentUser):
    return db.scalars(select(CreditCard).where(CreditCard.user_id == user.id).order_by(CreditCard.due_date, CreditCard.id)).all()

def check_card(data):
    if data.due_amount > data.outstanding:
        raise HTTPException(422, "Statement amount due cannot exceed outstanding balance.")

@router.post("/credit-cards", response_model=CreditCardRead, status_code=201)
def create_card(data: CreditCardWrite, db: DB, user: CurrentUser):
    lock_account(db, user.id)
    check_card(data)
    row = CreditCard(user_id=user.id, **data.model_dump())
    db.add(row)
    db.commit()
    return row

@router.put("/credit-cards/{id}", response_model=CreditCardRead)
def update_card(id: int, data: CreditCardWrite, db: DB, user: CurrentUser):
    lock_account(db, user.id)
    check_card(data)
    row = owned(db, CreditCard, user.id, id)
    for key, value in data.model_dump().items():
        setattr(row, key, value)
    db.commit()
    return row

@router.delete("/credit-cards/{id}", status_code=204)
def delete_card(id: int, db: DB, user: CurrentUser):
    lock_account(db, user.id)
    db.delete(owned(db, CreditCard, user.id, id))
    db.commit()
    return Response(status_code=204)
