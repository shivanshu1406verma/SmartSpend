import pytest
from sqlalchemy import select
from app.core.time import today
from app.database.session import SessionLocal
from app.models import PaymentMethod, Transaction, RecurringTransaction
from app.services.categories import suggest_category_name

@pytest.mark.parametrize("description,kind,expected",[
    ("Zomato dinner","expense","Food & Groceries"),
    ("monthly HOUSE RENT","expense","Rent"),
    ("Uber cab","expense","Transportation"),
    ("Bought shoes from Myntra","expense","Shopping"),
    ("Amazon Prime subscription","expense","Entertainment"),
    ("Apollo pharmacy medicine","expense","Healthcare"),
    ("Udemy online course","expense","Education"),
    ("Jio mobile recharge","expense","Bills & Utilities"),
    ("IRCTC train ticket","expense","Travel"),
    ("Haircut at salon","expense","Personal Care"),
    ("किराया","expense","Rent"),
    ("ताज़ा सब्जी","expense","Food & Groceries"),
    ("SALARY CREDIT","income","Monthly Salary"),
    ("Upwork client project","income","Freelancing"),
    ("Business income","income","Business Income"),
    ("FD interest","income","Investments"),
    ("UPI cashback","income","Cashback"),
    ("payment","income","Other Income"),
    ("unidentified payment","expense","Other"),
    ("Uber hotel","expense","Other"),
    ("cuber","expense","Other"),
])
def test_description_rules(description,kind,expected):
    assert suggest_category_name(description,kind)[0]==expected

def test_auto_category_api_and_manual_override(clients,refs):
    a,_=clients
    r=a.post("/api/transactions/suggest-category",json={"description":"Blinkit groceries","type":"expense"})
    assert r.status_code==200,r.text
    assert r.json()=={"category_id":refs[0]["Food & Groceries"],"category":"Food & Groceries","matched":True}
    ambiguous=a.post("/api/transactions/suggest-category",json={"description":"unknown","type":"income"}).json()
    assert ambiguous["category"]=="Other Income" and not ambiguous["matched"]
    base={"description":"Uber ride","type":"expense","amount":"150","payment_method_id":refs[1]["UPI"],"transaction_date":today().isoformat()}
    created=a.post("/api/transactions",json=base)
    assert created.status_code==201 and created.json()["category"]=="Transportation"
    tid=created.json()["id"]
    edited=a.put(f"/api/transactions/{tid}",json={**base,"description":"Wifi bill"})
    assert edited.status_code==200 and edited.json()["category"]=="Bills & Utilities"
    manual=a.post("/api/transactions",json={**base,"category_id":refs[0]["Other"]})
    assert manual.status_code==201 and manual.json()["category"]=="Other"
    rule={k:v for k,v in base.items() if k!="transaction_date"}
    rule.update(description="Monthly rent",frequency="monthly",start_date=today().isoformat())
    recurring=a.post("/api/recurring",json=rule)
    assert recurring.status_code==201 and recurring.json()["category"]=="Rent"


def test_payment_options_preserve_legacy_records(clients,refs):
    a,_=clients
    assert [p["name"] for p in a.get("/api/reference").json()["payment_methods"]]==["UPI","Cash","Credit Card"]
    uid=a.get("/api/users/me").json()["id"]
    cat=refs[0]["Food & Groceries"]
    with SessionLocal() as db:
        method=db.scalar(select(PaymentMethod).where(PaymentMethod.name=="Debit Card"))
        if method is None:
            method=PaymentMethod(name="Debit Card");db.add(method);db.flush()
        legacy_id=method.id
        tx=Transaction(user_id=uid,category_id=cat,payment_method_id=legacy_id,type="expense",description="Old groceries",amount=25,transaction_date=today())
        rule=RecurringTransaction(user_id=uid,category_id=cat,payment_method_id=legacy_id,type="expense",description="Old groceries",amount=25,frequency="monthly",start_date=today(),next_due_date=today(),active=True)
        db.add_all([tx,rule]);db.commit()
        tid,rid=tx.id,rule.id
    assert [p["name"] for p in a.get("/api/reference").json()["payment_methods"]]==["UPI","Cash","Credit Card"]
    assert a.get(f"/api/transactions/{tid}").json()["payment_method"]=="Debit Card"
    payload={"description":"Groceries","type":"expense","category_id":cat,"amount":"30","payment_method_id":legacy_id,"transaction_date":today().isoformat()}
    assert a.post("/api/transactions",json=payload).status_code==422
    assert a.put(f"/api/transactions/{tid}",json=payload).json()["payment_method"]=="Debit Card"
    rec={k:v for k,v in payload.items() if k!="transaction_date"}
    rec.update(frequency="monthly",start_date=today().isoformat(),active=True)
    assert a.post("/api/recurring",json=rec).status_code==422
    assert a.put(f"/api/recurring/{rid}",json=rec).json()["payment_method"]=="Debit Card"
    assert a.put(f"/api/transactions/{tid}",json={**payload,"payment_method_id":refs[1]["UPI"]}).json()["payment_method"]=="UPI"
    assert a.put(f"/api/transactions/{tid}",json=payload).status_code==422
