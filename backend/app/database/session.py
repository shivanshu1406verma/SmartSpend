from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import NullPool
from app.core.config import settings

class Base(DeclarativeBase):
    pass

s = settings()
engine_options = {"pool_pre_ping": True}
if s.database_url.startswith("sqlite"):
    engine_options["connect_args"] = {"check_same_thread": False}
elif s.vercel:
    # Neon supplies the shared connection pool; don't hold idle connections
    # open in individual serverless instances.
    engine_options["poolclass"] = NullPool
engine = create_engine(s.database_url, **engine_options)
if s.database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def sqlite_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

def get_db():
    with SessionLocal() as db:
        yield db
