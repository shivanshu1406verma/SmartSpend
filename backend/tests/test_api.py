from datetime import timedelta,date
from decimal import Decimal
from fastapi.testclient import TestClient
from app.main import app
from app.core.time import today
from app.services.recurring import advance,process_due
from app.database.session import SessionLocal
from app.models import Transaction
from sqlalchemy import select,func
import pytest

def entry(refs,**kwargs):
    cats,pay=refs
    return dict(amount="125.25",type="expense",category_id=cats["Food & Groceries"],payment_method_id=pay["UPI"],description="Lunch",transaction_date=today().isoformat(),notes="Test",**kwargs)

def test_unauthenticated():
    assert TestClient(app).get("/api/dashboard").status_code==401

def test_registration_login_logout(clients):
    a,b=clients
    profile=a.get("/api/users/me").json()
    token=a.cookies.get("smartspend_session")
    assert a.post("/api/auth/logout").status_code==200
    assert a.get("/api/users/me").status_code==401
    a.cookies.set("smartspend_session",token,path="/api")
    assert a.get("/api/users/me").status_code==401
    assert a.post("/api/auth/login",json={"email":profile["email"],"password":"invalid"}).status_code==401
    assert a.post("/api/auth/login",json={"email":profile["email"],"password":"StrongPass123!"}).status_code==200
    assert a.post("/api/auth/register",json={"name":"Duplicate","email":profile["email"],"password":"StrongPass123!"}).status_code==409

def test_transaction_crud_isolation_pagination(clients,refs):
    a,b=clients
    payload=entry(refs)
    r=a.post("/api/transactions",json=payload)
    assert r.status_code==201,r.text
    id=r.json()["id"]
    assert Decimal(r.json()["amount"])==Decimal("125.25")
    for method in ["get","put","delete"]:
        resp=getattr(b,method)(f"/api/transactions/{id}",**({"json":payload} if method=="put" else {}))
        assert resp.status_code==404
    assert b.get("/api/transactions").json()["total"]==0
    assert a.get("/api/transactions",params={"search":"lun","page_size":1}).json()["total"]==1
    assert a.get("/api/transactions",params={"category_id":refs[0]["Rent"]}).json()["total"]==0
    assert a.put(f"/api/transactions/{id}",json={**payload,"amount":"300.10"}).status_code==200
    assert a.delete(f"/api/transactions/{id}").status_code==204
    assert a.get(f"/api/transactions/{id}").status_code==404

def test_validation(clients,refs):
    a,_=clients
    payload=entry(refs)
    for override in [{"amount":"-1"},{"amount":"1.123"},{"category_id":refs[0]["Monthly Salary"]},{"payment_method_id":9999},{"transaction_date":(today()+timedelta(days=1)).isoformat()},{"user_id":999}]:
        assert a.post("/api/transactions",json={**payload,**override}).status_code==422
    assert a.post("/api/transactions",json=payload,headers={"origin":"https://evil.example"}).status_code==403

def test_income_and_analytics_decimal(clients,refs):
    a,b=clients
    e=entry(refs)
    assert a.post("/api/transactions",json=e).status_code==201
    assert a.post("/api/transactions",json={**e,"type":"income","category_id":refs[0]["Monthly Salary"],"description":"Salary","amount":"1000.10"}).status_code==201
    assert a.get("/api/income").json()["total"]==1
    data=a.get("/api/dashboard").json()
    assert Decimal(data["income"])==Decimal("1000.10")
    assert Decimal(data["expenses"])==Decimal("125.25")
    assert Decimal(data["balance"])==Decimal("874.85")
    assert data["highest_category"]=="Food & Groceries"
    assert b.get("/api/dashboard").json()["income"]=="0.00"
    assert a.get("/api/analytics",params={"start":"2026-01-03","end":"2026-01-01"}).status_code==422

def test_budgets_and_alerts(clients,refs):
    a,b=clients
    payload={"month":today().isoformat(),"category_id":refs[0]["Food & Groceries"],"amount":"100"}
    r=a.post("/api/budgets",json=payload)
    assert r.status_code==201
    id=r.json()["id"]
    assert a.post("/api/budgets",json=payload).status_code==409
    assert a.post("/api/budgets",json={**payload,"category_id":None}).status_code==201
    assert a.post("/api/budgets",json={**payload,"category_id":None}).status_code==409
    assert b.delete(f"/api/budgets/{id}").status_code==404
    tx=a.post("/api/transactions",json={**entry(refs),"amount":"80.00"}).json()
    rows=a.get("/api/budgets").json()
    assert all(row["status"]=="warning" for row in rows)
    a.put(f"/api/transactions/{tx['id']}",json={**entry(refs),"amount":"100"})
    assert all(row["status"]=="exceeded" for row in a.get("/api/budgets").json())
    assert len(b.get("/api/budgets").json())==0
    assert a.put(f"/api/budgets/{id}",json={**payload,"amount":"200"}).json()["status"]=="on_track"
    assert a.delete(f"/api/budgets/{id}").status_code==204

def test_goals(clients):
    a,b=clients
    payload={"name":"Laptop","target_amount":"100000","current_amount":"25000","target_date":today().isoformat()}
    r=a.post("/api/goals",json=payload)
    assert r.status_code==201
    assert r.json()["percentage"]==25
    id=r.json()["id"]
    assert b.put(f"/api/goals/{id}",json=payload).status_code==404
    assert b.get("/api/goals").json()==[]
    assert a.put(f"/api/goals/{id}",json={**payload,"current_amount":"50000"}).json()["percentage"]==50
    assert a.delete(f"/api/goals/{id}").status_code==204

def test_recurrence_and_no_duplicates(clients,refs):
    a,b=clients
    payload=entry(refs)
    payload.pop("transaction_date")
    payload.update(frequency="daily",start_date=(today()-timedelta(days=2)).isoformat(),active=True)
    r=a.post("/api/recurring",json=payload)
    assert r.status_code==201,r.text
    id=r.json()["id"]
    assert b.put(f"/api/recurring/{id}",json=payload).status_code==404
    assert b.get("/api/recurring").json()==[]
    assert a.post("/api/recurring/process").json()["created"]==3
    assert a.post("/api/recurring/process").json()["created"]==0
    assert a.get("/api/transactions").json()["total"]==3
    assert a.delete(f"/api/recurring/{id}").status_code==204
    assert a.get("/api/transactions").json()["total"]==3

def test_concurrent_pg_processing(clients,refs):
    from concurrent.futures import ThreadPoolExecutor
    from app.database.session import engine
    if engine.dialect.name!="postgresql": pytest.skip("PostgreSQL row-lock concurrency test.")
    a,_=clients
    payload=entry(refs);payload.pop("transaction_date")
    payload.update(frequency="daily",start_date=(today()-timedelta(days=2)).isoformat())
    assert a.post("/api/recurring",json=payload).status_code==201
    uid=a.get("/api/users/me").json()["id"]
    def run():
        with SessionLocal() as db:return process_due(db,uid)
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(lambda _:run(),range(2)))==[0,3]
    assert a.get("/api/transactions").json()["total"]==3

def test_month_end_anchor():
    assert advance(date(2024,1,31),"monthly",date(2024,1,31))==date(2024,2,29)
    assert advance(date(2024,2,29),"monthly",date(2024,1,31))==date(2024,3,31)
    assert advance(date(2024,2,29),"yearly",date(2024,2,29))==date(2025,2,28)
    assert advance(date(2025,2,28),"yearly",date(2024,2,29))==date(2026,2,28)

def test_export(clients,refs):
    a,b=clients
    a.post("/api/transactions",json={**entry(refs),"description":"=HYPERLINK(test)","notes":"Private example"})
    csv=a.get("/api/reports/csv")
    assert csv.status_code==200 and "'=HYPERLINK(test)" in csv.text and "125.25" in csv.text
    assert "Private example" not in b.get("/api/reports/csv").text
    pdf=a.get("/api/reports/pdf")
    assert pdf.status_code==200 and pdf.content.startswith(b"%PDF")

def test_password_reset_and_profile(clients,monkeypatch):
    a,b=clients
    user=a.get("/api/users/me").json()
    captured=[]
    monkeypatch.setattr("app.api.auth.send_reset_email",lambda email,token:captured.append((email,token)))
    assert a.post("/api/auth/forgot-password",json={"email":user["email"]}).status_code==200
    assert captured[0][0]==user["email"]
    token=captured[0][1]
    assert a.post("/api/auth/reset-password",json={"token":token,"password":"NewPassword123!"}).status_code==200
    assert a.post("/api/auth/reset-password",json={"token":token,"password":"NewPassword123!"}).status_code==400
    assert a.get("/api/users/me").status_code==401
    assert a.post("/api/auth/login",json={"email":user["email"],"password":"NewPassword123!"}).status_code==200
    assert a.put("/api/users/me",json={"name":"Updated","email":user["email"]}).json()["name"]=="Updated"
    assert a.put("/api/users/me/password",json={"current_password":"NewPassword123!","password":"AnotherPassword123!"}).status_code==200

def test_example_import_disabled(clients, refs):
    a,b=clients
    # An old client cannot insert demo records through the removed API.
    assert a.post("/api/transactions",json=entry(refs)).status_code == 201
    assert a.post("/api/sample-data").status_code == 404
    assert b.post("/api/sample-data").status_code == 404
    assert a.get("/api/transactions").json()["total"] == 1
    assert b.get("/api/transactions").json()["total"] == 0
    assert "/api/sample-data" not in a.get("/api/openapi.json").json()["paths"]
