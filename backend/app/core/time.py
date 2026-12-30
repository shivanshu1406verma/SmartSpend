from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from .config import settings

def now():
    return datetime.now(timezone.utc)

def today():
    return datetime.now(ZoneInfo(settings().timezone)).date()
