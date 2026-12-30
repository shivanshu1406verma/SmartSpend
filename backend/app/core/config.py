from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str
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

    def validate_security(self):
        if len(self.jwt_secret) < 32 or self.jwt_secret.startswith("replace-with-"):
            raise RuntimeError("JWT_SECRET must contain at least 32 characters.")

@lru_cache
def settings() -> Settings:
    s = Settings()
    s.validate_security()
    return s
