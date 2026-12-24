from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from app.models.models import TokenRecord

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime:
    return datetime.now(IST)


def is_today():
    """Filter for tokens created since midnight IST (created_at is stored as naive UTC)."""
    midnight = now_ist().replace(hour=0, minute=0, second=0, microsecond=0)
    return TokenRecord.created_at >= midnight.astimezone(timezone.utc).replace(tzinfo=None)
