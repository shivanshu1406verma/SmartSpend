from calendar import monthrange
from datetime import date,timedelta
from sqlalchemy import select
from app.models import RecurringTransaction,Transaction,User
from app.core.time import today

def advance(d,frequency,anchor):
    if frequency=="daily": return d+timedelta(days=1)
    if frequency=="weekly": return d+timedelta(days=7)
    if frequency=="monthly":
        year,month=d.year+(d.month==12),d.month%12+1
    else:
        year,month=d.year+1,anchor.month
    return date(year,month,min(anchor.day,monthrange(year,month)[1]))

def process_due(db,user_id,through=None,limit=1000):
    through=through or today()
    # Serializes processing for this account; unique recurring occurrence is an independent guard.
    db.scalar(select(User.id).where(User.id==user_id).with_for_update())
    rules=db.scalars(select(RecurringTransaction).where(RecurringTransaction.user_id==user_id,RecurringTransaction.active.is_(True),RecurringTransaction.next_due_date<=through).order_by(RecurringTransaction.next_due_date).with_for_update()).all()
    created,processed=0,0
    for rule in rules:
        while rule.next_due_date<=through and processed<limit:
            due=rule.next_due_date
            exists=db.scalar(select(Transaction.id).where(Transaction.recurring_id==rule.id,Transaction.occurrence_date==due))
            if not exists:
                db.add(Transaction(user_id=user_id,recurring_id=rule.id,occurrence_date=due,transaction_date=due,amount=rule.amount,type=rule.type,description=rule.description,notes=rule.notes,category_id=rule.category_id,custom_category_id=rule.custom_category_id,payment_method_id=rule.payment_method_id))
                created+=1
            rule.next_due_date=advance(due,rule.frequency,rule.start_date)
            processed+=1
        if processed>=limit: break
    db.commit()
    return created
