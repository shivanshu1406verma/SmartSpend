from alembic import context
from sqlalchemy import create_engine
from app.core.config import settings
from app.database.session import Base
import app.models
target_metadata=Base.metadata
def offline():
    context.configure(url=settings().database_url,target_metadata=target_metadata,literal_binds=True,dialect_opts={"paramstyle":"named"})
    with context.begin_transaction(): context.run_migrations()
def online():
    engine=create_engine(settings().database_url)
    with engine.connect() as conn:
        context.configure(connection=conn,target_metadata=target_metadata)
        with context.begin_transaction(): context.run_migrations()
if context.is_offline_mode(): offline()
else: online()
