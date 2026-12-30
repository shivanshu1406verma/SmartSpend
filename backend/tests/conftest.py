import os,tempfile
from pathlib import Path
from urllib.parse import urlparse
import pytest
from fastapi.testclient import TestClient

test_url=os.getenv("TEST_DATABASE_URL")
if test_url and urlparse(test_url).path!="/smartspend_test":
    raise RuntimeError("Tests require a dedicated database named smartspend_test.")
tempdir=tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"]=test_url or f"sqlite:///{Path(tempdir.name) / 'test.db'}"
os.environ["JWT_SECRET"]="test-only-key-never-use-this-in-production-0123456789"
os.environ["COOKIE_SECURE"]="false"
os.environ["APP_URL"]="http://testserver"

from app.database.session import Base,engine,SessionLocal
from app.database.seed import seed_reference_data
from app.main import app
from app.main import attempts

@pytest.fixture(scope="session",autouse=True)
def database():
    Base.metadata.create_all(engine)
    with SessionLocal() as db: seed_reference_data(db)
    yield
    Base.metadata.drop_all(engine)
    engine.dispose()
    tempdir.cleanup()

@pytest.fixture(autouse=True)
def clear_limiter():
    attempts.clear()

@pytest.fixture
def clients():
    from uuid import uuid4
    a,b=TestClient(app),TestClient(app)
    with a,b:
        for client in (a,b):
            r=client.post("/api/auth/register",json={"name":"Test Account","email":f"{uuid4().hex}@example.com","password":"StrongPass123!"})
            assert r.status_code==201,r.text
        yield a,b

@pytest.fixture
def refs(clients):
    r=clients[0].get("/api/reference").json()
    return {c["name"]:c["id"] for c in r["categories"]},{p["name"]:p["id"] for p in r["payment_methods"]}
