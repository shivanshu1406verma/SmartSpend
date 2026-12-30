"""Apply backwards-compatible schema upgrades only in production builds."""
import os
from alembic import command
from alembic.config import Config

if __name__ == "__main__":
    environment = os.getenv("VERCEL_ENV")
    if environment not in {"production", "preview", "development"}:
        raise RuntimeError("Enable Vercel system environment variables before building SmartSpend.")
    if environment == "production":
        if not os.getenv("DATABASE_URL"):
            raise RuntimeError("Production database configuration is missing.")
        command.upgrade(Config("alembic.ini"), "head")
        print("SmartSpend database schema is ready.")
    else:
        print("Skipping production migrations outside the production environment.")
