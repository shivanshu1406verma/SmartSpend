from decimal import Decimal
from datetime import date
from sqlalchemy import select,func
from fastapi import HTTPException
from app.models import User,Transaction,Category,PaymentMethod,Budget,SavingsGoal,RecurringTransaction
from app.services.analytics import month_offset
from app.services.recurring import advance
from app.core.time import today

def load_examples(db,user_id):
    db.scalar(select(User.id).where(User.id==user_id).with_for_update())
    if any(db.scalar(select(func.count()).select_from(model).where(model.user_id==user_id)) for model in (Transaction,Budget,SavingsGoal,RecurringTransaction)):
        raise HTTPException(409,"Sample data can be loaded only into an empty account.")
    d=today()
    month=d.replace(day=1)
    cats={c.name:c for c in db.scalars(select(Category)).all()}
    pay={p.name:p.id for p in db.scalars(select(PaymentMethod)).all()}
    expenses=[("Apartment rent","Rent",15000,"Net Banking",2),("Weekly groceries","Food & Groceries",2850,"UPI",4),("Metro and cab rides","Transportation",1800,"UPI",6),("Electricity & internet","Bills & Utilities",2400,"UPI",8),("Online shopping","Shopping",3200,"Credit Card",11),("Dinner with friends","Food & Groceries",1500,"UPI",15),("Movie tickets","Entertainment",950,"Credit Card",18),("Pharmacy","Healthcare",650,"UPI",21),("Weekend groceries","Food & Groceries",2200,"Debit Card",23),("Coffee & snacks","Food & Groceries",480,"Cash",25)]
    for i in range(-5,1):
        m=month_offset(month,i)
        for desc,cat,amt,method,day in [("Monthly salary","Monthly Salary",65000,"Net Banking",1),("Freelance project","Freelancing",8000,"Net Banking",10)]+expenses:
            dt=m.replace(day=day)
            if dt>d: continue
            category=cats[cat]
            amount=amt if i==0 or category.type=="income" or cat=="Rent" else round(amt*(1+i*0.04))
            db.add(Transaction(user_id=user_id,category_id=category.id,payment_method_id=pay[method],amount=Decimal(amount),type=category.type,description=desc,transaction_date=dt))
    for name,amount in [(None,40000),("Rent",15000),("Food & Groceries",8000),("Transportation",4000),("Shopping",5000),("Bills & Utilities",3500)]:
        db.add(Budget(user_id=user_id,category_id=cats[name].id if name else None,amount=Decimal(amount),month=month))
    for name,target,current,offset in [("Emergency fund",150000,62500,6),("New laptop",85000,32000,4),("Goa vacation",40000,15500,3)]:
        db.add(SavingsGoal(user_id=user_id,name=name,target_amount=Decimal(target),current_amount=Decimal(current),target_date=month_offset(month,offset)))
    for desc,cat,amount,method,day in [("Apartment rent","Rent",15000,"Net Banking",2),("Monthly salary","Monthly Salary",65000,"Net Banking",1),("Internet subscription","Bills & Utilities",799,"UPI",8)]:
        due=month_offset(month,1).replace(day=day)
        c=cats[cat]
        db.add(RecurringTransaction(user_id=user_id,description=desc,category_id=c.id,payment_method_id=pay[method],amount=Decimal(amount),type=c.type,frequency="monthly",start_date=due,next_due_date=due,active=True))
    db.commit()
