from datetime import timedelta
from decimal import Decimal
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from app.core.time import today
from app.database.session import engine

def entry(refs, **changes):
    return {"type":"expense","amount":"125.25","description":"Office coffee",
            "payment_method_id":refs[1]["UPI"],"transaction_date":today().isoformat(),**changes}

def test_private_categories_and_learned_suggestions(clients,refs):
    a,b=clients
    r=a.post("/api/categories",json={"name":"Office snacks","type":"expense"})
    assert r.status_code==201,r.text
    cid=r.json()["id"]
    assert cid<0
    assert a.post("/api/categories",json={"name":"office snacks","type":"expense"}).status_code==409
    assert all(c["id"]!=cid for c in b.get("/api/reference").json()["categories"])
    assert b.post("/api/categories",json={"name":"Office snacks","type":"expense"}).status_code==201
    assert b.put(f"/api/categories/{cid}",json={"name":"Stolen","type":"expense"}).status_code==404
    assert b.post("/api/transactions",json=entry(refs,category_id=cid)).status_code==422
    assert b.post("/api/budgets",json={"amount":"500","category_id":cid,"month":today().isoformat()}).status_code==422
    assert b.post("/api/recurring",json={"type":"expense","amount":"10","description":"Office coffee","category_id":cid,"payment_method_id":refs[1]["UPI"],"frequency":"monthly","start_date":today().isoformat()}).status_code==422
    saved=a.post("/api/transactions",json=entry(refs,category_id=cid))
    assert saved.status_code==201,saved.text
    assert saved.json()["category"]=="Office snacks"
    suggestion=a.post("/api/transactions/suggest-category",json={"description":"OFFICE coffee!","type":"expense"}).json()
    assert suggestion["category_id"]==cid
    assert b.post("/api/transactions/suggest-category",json={"description":"office coffee","type":"expense"}).json()["category"]=="Food & Groceries"
    auto=a.post("/api/transactions",json=entry(refs,description="OFFICE coffee!"))
    assert auto.status_code==201,auto.text
    assert auto.json()["category_id"]==cid
    assert a.get("/api/transactions",params={"category_id":cid}).json()["total"]==2
    budget=a.post("/api/budgets",json={"amount":"1000","category_id":cid,"month":today().isoformat()})
    assert budget.status_code==201,budget.text
    assert Decimal(budget.json()["spent"])==Decimal("250.50")
    assert a.post("/api/budgets",json={"amount":"2000","month":today().isoformat()}).status_code==201
    assert a.delete(f"/api/categories/{cid}").status_code==409
    assert a.put(f"/api/categories/{cid}",json={"name":"Office treats","type":"expense"}).status_code==200
    dashboard=a.get("/api/dashboard").json()
    assert dashboard["categories"][0]["name"]=="Office treats"
    assert dashboard["current_month_expenses"]=="250.50"
    assert a.get("/api/reports/csv").status_code==200
    assert a.post("/api/recurring",json={"amount":"10","type":"expense","description":"Tea","category_id":cid,"payment_method_id":refs[1]["Cash"],"frequency":"monthly","start_date":today().isoformat()}).status_code==201
    assert a.post("/api/recurring/process").json()["created"]==1
    assert a.get("/api/transactions",params={"category_id":cid}).json()["total"]==3

def test_credit_card_tracking_and_isolation(clients,refs):
    a,b=clients
    card={"name":"HDFC Millennia","outstanding":"12000.50","due_amount":"5000","due_date":(today()+timedelta(days=7)).isoformat()}
    r=a.post("/api/credit-cards",json=card)
    assert r.status_code==201,r.text
    cid=r.json()["id"]
    assert b.get("/api/credit-cards").json()==[]
    assert b.put(f"/api/credit-cards/{cid}",json=card).status_code==404
    assert b.delete(f"/api/credit-cards/{cid}").status_code==404
    assert a.put(f"/api/credit-cards/{cid}",json={**card,"due_amount":"13000"}).status_code==422
    assert a.put(f"/api/credit-cards/{cid}",json={**card,"outstanding":"7000.50","due_amount":"0"}).status_code==200
    assert a.get("/api/transactions").json()["total"]==0

def test_idempotency_and_clear_generation(clients,refs):
    a,b=clients
    user=a.get("/api/users/me").json()
    draft=entry(refs,request_id=str(uuid4()),account_id=user["id"],finance_version=user["finance_version"])
    first=a.post("/api/sync/transactions",json=draft)
    assert first.status_code==201,first.text
    second=a.post("/api/sync/transactions",json=draft)
    assert second.status_code==201 and first.json()["id"]==second.json()["id"]
    assert a.get("/api/transactions").json()["total"]==1
    assert b.post("/api/sync/transactions",json=draft).status_code==409
    assert a.post("/api/sync/transactions",json={**draft,"amount":"12"}).status_code==409
    assert a.delete(f'/api/transactions/{first.json()["id"]}').status_code==204
    assert a.post("/api/sync/transactions",json=draft).status_code==409
    # Clear invalidates offline requests created but never delivered.
    unsent={**draft,"request_id":str(uuid4())}
    assert a.request("DELETE","/api/users/me/financial-data",json={"current_password":"StrongPass123!","confirmation":"CLEAR"}).status_code==200
    assert a.post("/api/sync/transactions",json=unsent).status_code==409
    assert a.get("/api/transactions").json()["total"]==0

def test_clear_and_delete_include_custom_categories_cards_and_receipts(clients,refs):
    a,b=clients
    for action in ("CLEAR","DELETE"):
        uid=a.get("/api/users/me").json()
        cid=a.post("/api/categories",json={"name":"Private project","type":"expense"}).json()["id"]
        assert a.post("/api/sync/transactions",json=entry(refs,category_id=cid,request_id=str(uuid4()),account_id=uid["id"],finance_version=uid["finance_version"])).status_code==201
        assert a.post("/api/budgets",json={"category_id":cid,"amount":"300","month":today().isoformat()}).status_code==201
        assert a.post("/api/credit-cards",json={"name":"Card","outstanding":"30","due_amount":"30","due_date":today().isoformat()}).status_code==201
        url="/api/users/me"+("/financial-data" if action=="CLEAR" else "")
        r=a.request("DELETE",url,json={"current_password":"StrongPass123!","confirmation":action})
        assert r.status_code==200,r.text
        if action=="CLEAR":
            assert a.get("/api/credit-cards").json()==[]
            assert all(c["user_id"] is None for c in a.get("/api/reference").json()["categories"])
        else:
            assert a.get("/api/users/me").status_code==401

def test_concurrent_sync_requests_are_idempotent(clients,refs):
    import pytest
    if engine.dialect.name!="postgresql":
        pytest.skip("Requires PostgreSQL row locks")
    a,b=clients
    uid=a.get("/api/users/me").json()
    draft=entry(refs,request_id=str(uuid4()),account_id=uid["id"],finance_version=uid["finance_version"])
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:a.post("/api/sync/transactions",json=draft),range(2)))
    assert all(r.status_code==201 for r in results),[r.text for r in results]
    assert results[0].json()["id"]==results[1].json()["id"]
    assert a.get("/api/transactions").json()["total"]==1
