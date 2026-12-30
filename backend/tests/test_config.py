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
