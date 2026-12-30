from sqlalchemy.engine import make_url
from app.core.config import Settings


def test_postgres_password_with_reserved_characters():
    password = "test@only:/#?%+"
    config = Settings(
        _env_file=None,
        database_url=None,
        postgres_user="smartspend",
        postgres_password=password,
        postgres_host="db",
        postgres_port=5432,
        postgres_db="smartspend",
    )
    url = make_url(config.database_url)
    assert url.host == "db"
    assert url.password == password
    assert url.username == "smartspend"
    assert url.database == "smartspend"


def test_explicit_database_url_still_supported():
    config = Settings(_env_file=None, database_url="sqlite:///test.db")
    assert config.database_url == "sqlite:///test.db"


def test_neon_url_and_vercel_origin(monkeypatch):
    monkeypatch.delenv("APP_URL", raising=False)
    config = Settings(
        _env_file=None,
        database_url="postgresql://user:test%40pwd@db.example.com/finance?sslmode=require",
        vercel=True,
        vercel_project_production_url="smartspend-example.vercel.app",
        cookie_secure=True,
    )
    assert make_url(config.database_url).drivername == "postgresql+psycopg"
    assert make_url(config.database_url).password == "test@pwd"
    assert make_url(config.database_url).query["sslmode"] == "require"
    assert config.app_url == "https://smartspend-example.vercel.app"


def test_vercel_rejects_insecure_cookie(monkeypatch):
    import pytest
    monkeypatch.delenv("APP_URL", raising=False)
    with pytest.raises(ValueError, match="secure cookies"):
        Settings(_env_file=None, vercel=True,
                 vercel_project_production_url="example.vercel.app",
                 cookie_secure=False)
