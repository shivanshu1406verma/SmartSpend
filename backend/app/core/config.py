from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, SecretStr, model_validator
from sqlalchemy.engine import URL

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str | None = Field(default=None, repr=False)
    postgres_host: str = "db"
    postgres_port: int = 5432
    postgres_user: str = "smartspend"
    postgres_password: SecretStr | None = None
    postgres_db: str = "smartspend"
    jwt_secret: str
    token_minutes: int = 720
    cookie_secure: bool = True
    app_url: str = "http://localhost:5173"
    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_tls: bool = False
    mail_from: str = "SmartSpend <no-reply@smartspend.local>"
    timezone: str = "Asia/Kolkata"

    @model_validator(mode="after")
    def build_database_url(self):
        # DATABASE_URL remains supported for local development and external DBs.
        # Docker Compose passes password and host separately so punctuation in
        # a password is escaped by SQLAlchemy, not mistaken for a hostname.
        if not self.database_url:
            if self.postgres_password is None or not self.postgres_password.get_secret_value():
                raise ValueError("Set DATABASE_URL or POSTGRES_PASSWORD.")
            self.database_url = URL.create(
                "postgresql+psycopg",
                username=self.postgres_user,
                password=self.postgres_password.get_secret_value(),
                host=self.postgres_host,
                port=self.postgres_port,
                database=self.postgres_db,
            ).render_as_string(hide_password=False)
        return self

    def validate_security(self):
        if len(self.jwt_secret) < 32 or self.jwt_secret.startswith("replace-with-"):
            raise RuntimeError("JWT_SECRET must contain at least 32 characters.")

@lru_cache
def settings() -> Settings:
    s = Settings()
    s.validate_security()
    return s
