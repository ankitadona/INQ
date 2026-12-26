from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from sqlalchemy import and_, or_
from app.models.models import TokenRecord

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime:
    return datetime.now(IST)


def is_weekend() -> bool:
    return now_ist().weekday() >= 5  # Saturday or Sunday


def require_weekday():
    """Printing and café take no orders while the college is closed."""
    if is_weekend():
        raise HTTPException(status_code=409, detail="Closed on Saturday and Sunday. Please come back on Monday.")


def _utc(moment: datetime) -> datetime:
    return moment.astimezone(timezone.utc).replace(tzinfo=None)


def is_today():
    """
    Filter for tokens in the current queue (created_at is stored as naive UTC).
    Queues restart at midnight IST, but Dean tokens taken after the 5 PM close
    stay for the next working day.
    """
    midnight = now_ist().replace(hour=0, minute=0, second=0, microsecond=0)
    last_workday = midnight - timedelta(days=1)
    while last_workday.weekday() >= 5:
        last_workday -= timedelta(days=1)
    last_close = last_workday.replace(hour=17)
    return or_(
        TokenRecord.created_at >= _utc(midnight),
        and_(TokenRecord.service_id == "dean", TokenRecord.created_at >= _utc(last_close)),
    )
