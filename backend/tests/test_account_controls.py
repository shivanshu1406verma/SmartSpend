from datetime import timedelta
from decimal import Decimal
from fastapi.testclient import TestClient
from sqlalchemy import select, func

from app.core.time import today, now
from app.database.session import SessionLocal
from app.main import app
from app.models import User, AuthSession, PasswordReset, Transaction, Budget, SavingsGoal, RecurringTransaction

PASSWORD="StrongPass123!"


def populate(client, refs):
    cats,pay=refs
    basic=dict(amount="125.50",type="expense",category_id=cats["Food & Groceries"],payment_method_id=pay["UPI"],description="Lunch",notes=None)
    assert client.post("/api/transactions",json={**basic,"transaction_date":today().isoformat()}).status_code==201
    assert client.post("/api/transactions",json={**basic,"type":"income","category_id":cats["Monthly Salary"],"description":"Salary","transaction_date":today().isoformat()}).status_code==201
    assert client.post("/api/budgets",json={"category_id":None,"month":today().isoformat(),"amount":"1000"}).status_code==201
    assert client.post("/api/goals",json={"name":"Emergency","target_amount":"10000","current_amount":"1000","target_date":today().isoformat()}).status_code==201
    assert client.post("/api/recurring",json={**basic,"frequency":"monthly","start_date":today().isoformat(),"active":True}).status_code==201
    assert client.post("/api/recurring/process").json()["created"]==1


def scoped_counts(uid):
    with SessionLocal() as db:
        return {model.__tablename__:db.scalar(select(func.count()).select_from(model).where(model.user_id==uid))
                for model in (Transaction,Budget,SavingsGoal,RecurringTransaction,AuthSession,PasswordReset)}


def test_clear_all_financial_data_only_after_confirmation(clients,refs):
    a,b=clients
    populate(a,refs);populate(b,refs)
    ua,ub=a.get("/api/users/me").json(),b.get("/api/users/me").json()
    before_a,before_b=scoped_counts(ua["id"]),scoped_counts(ub["id"])
    url="/api/users/me/financial-data"
    assert a.request("DELETE",url,json={"current_password":"wrong","confirmation":"CLEAR"}).status_code==403
    assert a.request("DELETE",url,json={"current_password":PASSWORD,"confirmation":"DELETE"}).status_code==422
    assert a.request("DELETE",url,json={"current_password":PASSWORD,"confirmation":"CLEAR","user_id":ub["id"]}).status_code==422
    assert a.request("DELETE",url,json={"current_password":PASSWORD,"confirmation":"CLEAR"},headers={"origin":"https://evil.example"}).status_code==403
    assert scoped_counts(ua["id"])==before_a
    r=a.request("DELETE",url,json={"current_password":PASSWORD,"confirmation":"CLEAR"})
    assert r.status_code==200,r.text
    assert r.json()["removed"]=={"transactions":3,"budgets":1,"savings_goals":1,"recurring_transactions":1,"credit_cards":0,"custom_categories":0,"sync_receipts":0}
    after=scoped_counts(ua["id"])
    assert all(after[t]==0 for t in ["transactions","budgets","savings_goals","recurring_transactions"])
    assert after["auth_sessions"]==before_a["auth_sessions"]
    assert scoped_counts(ub["id"])==before_b
    assert a.get("/api/users/me").json()=={**ua,"finance_version":ua["finance_version"]+1}
    assert Decimal(a.get("/api/dashboard").json()["balance"])==0
    assert Decimal(a.get("/api/dashboard").json()["total_savings"])==0
    assert a.post("/api/recurring/process").json()["created"]==0
    assert a.request("DELETE",url,json={"current_password":PASSWORD,"confirmation":"CLEAR"}).json()["removed"]["transactions"]==0
    assert a.post("/api/transactions",json={"amount":"20","type":"expense","payment_method_id":refs[1]["UPI"],"description":"Groceries","transaction_date":today().isoformat()}).status_code==201


def test_delete_account_cascades_and_revokes_every_session(clients,refs):
    a,b=clients
    populate(a,refs);populate(b,refs)
    ua,ub=a.get("/api/users/me").json(),b.get("/api/users/me").json()
    before_b=scoped_counts(ub["id"])
    with TestClient(app) as other_session:
        assert other_session.post("/api/auth/login",json={"email":ua["email"],"password":PASSWORD}).status_code==200
        with SessionLocal() as db:
            db.add(PasswordReset(token_hash="a"*64,user_id=ua["id"],expires_at=now()+timedelta(minutes=10)))
            db.commit()
        path="/api/users/me"
        assert a.request("DELETE",path,json={"current_password":"wrong","confirmation":"DELETE"}).status_code==403
        assert a.request("DELETE",path,json={"current_password":PASSWORD,"confirmation":"CLEAR"}).status_code==422
        assert a.get(path).status_code==200
        result=a.request("DELETE",path,json={"current_password":PASSWORD,"confirmation":"DELETE"})
        assert result.status_code==200,result.text
        assert a.cookies.get("smartspend_session") is None
        assert a.get(path).status_code==401
        assert other_session.get(path).status_code==401
        assert all(v==0 for v in scoped_counts(ua["id"]).values())
        with SessionLocal() as db:
            assert db.get(User,ua["id"]) is None
        assert scoped_counts(ub["id"])==before_b
        assert b.get(path).json()==ub
        assert a.post("/api/auth/login",json={"email":ua["email"],"password":PASSWORD}).status_code==401
        assert a.post("/api/auth/register",json={"name":"Fresh account","email":ua["email"],"password":PASSWORD}).status_code==201
        assert a.get("/api/transactions").json()["total"]==0


def test_account_actions_require_authentication():
    c=TestClient(app)
    assert c.request("DELETE","/api/users/me",json={"current_password":PASSWORD,"confirmation":"DELETE"}).status_code==401
    assert c.request("DELETE","/api/users/me/financial-data",json={"current_password":PASSWORD,"confirmation":"CLEAR"}).status_code==401
