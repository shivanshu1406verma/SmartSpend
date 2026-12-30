from datetime import date,timedelta
from calendar import monthrange
from decimal import Decimal
import pandas as pd
from sqlalchemy import select,func
from fastapi import HTTPException
from app.models import Transaction,Category,SavingsGoal,CustomCategory
from app.schemas import AnalyticsRead
from app.services.budgets import get_budgets,month_end
from app.services.transactions import transaction_read,transaction_query
from app.core.time import today

ZERO=Decimal("0.00")
def month_offset(d,n):
    m=d.year*12+d.month-1+n
    return date(m//12,m%12+1,1)

def sum_amount(frame, kind):
    return sum(frame.loc[frame["type"]==kind,"amount"],ZERO)

def amount_frame(db,user_id,start,end):
    records=db.execute(select(Transaction.transaction_date,Transaction.type,Transaction.amount,func.coalesce(CustomCategory.name,Category.name).label("category")).join(Category,Transaction.category_id==Category.id).outerjoin(CustomCategory,(Transaction.custom_category_id==CustomCategory.id)&(CustomCategory.user_id==Transaction.user_id)).where(Transaction.user_id==user_id,Transaction.transaction_date>=start,Transaction.transaction_date<=end)).all()
    return pd.DataFrame(records,columns=["date","type","amount","category"])

def grouped(frame,kind):
    series=frame[frame.type==kind].groupby("category")["amount"].sum()
    return [{"name":k,"amount":v} for k,v in series.sort_values(ascending=False).items()]

def analytics(db,user_id,start=None,end=None):
    end=end or today()
    start=start or end.replace(day=1)
    if start>end or end>today() or (end-start).days>3660:
        raise HTTPException(422,"Select a valid past date range of up to 10 years.")
    anchor=end.replace(day=1)
    prior=month_offset(anchor,-1)
    comparison_end=prior.replace(day=min(end.day,monthrange(prior.year,prior.month)[1])) if end!=month_end(anchor) else month_end(prior)
    first=month_offset(anchor,-5)
    frame=amount_frame(db,user_id,min(first,start,prior),end)
    selected=frame[(frame.date>=start)&(frame.date<=end)]
    current=frame[(frame.date>=anchor)&(frame.date<=end)]
    previous=frame[(frame.date>=prior)&(frame.date<=comparison_end)]
    categories=grouped(selected,"expense")
    sources=grouped(selected,"income")
    income=sum_amount(selected,"income")
    expenses=sum_amount(selected,"expense")
    net=income-expenses
    avg=(expenses/Decimal((end-start).days+1)).quantize(Decimal(".01"))
    prior_expenses=sum_amount(previous,"expense")
    current_expenses=sum_amount(current,"expense")
    change=float((current_expenses-prior_expenses)/prior_expenses*100) if prior_expenses else None
    monthly=[]
    for n in range(6):
        month=month_offset(first,n)
        chunk=frame[(frame.date>=month)&(frame.date<=month_end(month))]
        monthly.append({"month":month.strftime("%b %Y"),"income":sum_amount(chunk,"income"),"expense":sum_amount(chunk,"expense")})
    # Group long ranges by month to keep chart payloads bounded.
    daily=[]
    if (end-start).days<=92:
        for d in pd.date_range(start,end):
            chunk=selected[selected.date==d.date()]
            daily.append({"month":d.strftime("%d %b"),"income":sum_amount(chunk,"income"),"expense":sum_amount(chunk,"expense")})
    else:
        m=start.replace(day=1)
        while m<=end:
            chunk=selected[(selected.date>=m)&(selected.date<=month_end(m))]
            daily.append({"month":m.strftime("%b %Y"),"income":sum_amount(chunk,"income"),"expense":sum_amount(chunk,"expense")})
            m=month_offset(m,1)
    budgets=get_budgets(db,user_id,anchor)
    overall=next((b for b in budgets if b.category_id is None),None)
    budget_limit=overall.amount if overall else sum((b.amount for b in budgets),ZERO)
    budget_spent=overall.spent if overall else sum((b.spent for b in budgets),ZERO)
    budget_util=float(budget_spent/budget_limit*100) if budget_limit else 0
    saved=Decimal(db.scalar(select(func.coalesce(func.sum(SavingsGoal.current_amount),0)).where(SavingsGoal.user_id==user_id)))
    insights=[]
    if categories:
        top=categories[0]
        insights.append({"title":"Top spending category","message":f"{top['name']} is your largest expense in this period (INR {top['amount']:,.2f}).","level":"info"})
    food_now=sum(current.loc[(current.type=="expense")&(current.category=="Food & Groceries"),"amount"],ZERO)
    food_prev=sum(previous.loc[(previous.type=="expense")&(previous.category=="Food & Groceries"),"amount"],ZERO)
    if food_prev and food_now!=food_prev:
        pct=(food_now-food_prev)/food_prev*100
        insights.append({"title":"Food & groceries trend","message":f"You spent {abs(pct):.0f}% {'more' if pct>0 else 'less'} on food this month compared with the equivalent prior-month period.","level":"warning" if pct>0 else "positive"})
    if change is not None:
        insights.append({"title":"Monthly spending comparison","message":f"Spending is {abs(change):.1f}% {'higher' if change>=0 else 'lower'} than the comparable period last month.","level":"warning" if change>0 else "positive"})
    for b in budgets:
        if b.status!="on_track":
            insights.append({"title":b.category,"message":f"You have used {b.percentage:.0f}% of your budget. {'Limit reached or exceeded.' if b.percentage>=100 else 'You are close to the limit.'}","level":"warning"})
    discretionary=sum((item["amount"] for item in categories if item["name"] in {"Shopping","Entertainment","Personal Care"}),ZERO)
    if discretionary:
        potential=(discretionary*Decimal(".10")).quantize(Decimal(".01"))
        insights.append({"title":"Potential savings","message":f"If you choose to reduce shopping, entertainment and personal care spending by 10%, you could save INR {potential:,.2f} over a similar period.","level":"positive"})
    insights.append({"title":"Average daily spending","message":f"Your average daily spending is INR {avg:,.2f} across the selected period.","level":"info"})
    recent=db.scalars(transaction_query(user_id,start=start,end=end).order_by(Transaction.transaction_date.desc(),Transaction.id.desc()).limit(8)).all()
    return AnalyticsRead(start=start,end=end,income=income,expenses=expenses,balance=net,total_savings=saved,savings_rate=float(net/income*100) if income else 0,avg_daily_spending=avg,highest_category=categories[0]["name"] if categories else None,current_month_expenses=current_expenses,comparison_start=prior,comparison_end=comparison_end,previous_expenses=prior_expenses,month_over_month=change,categories=categories,income_sources=sources,monthly=monthly,daily=daily,budgets=budgets,budget_limit=budget_limit,budget_spent=budget_spent,budget_utilization=budget_util,recent=[transaction_read(db,r) for r in recent],insights=insights)
