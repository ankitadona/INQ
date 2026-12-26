from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from sqlalchemy import and_, or_
from app.models.models import TokenRecord

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime:
    return datetime.now(IST)


def _utc(moment: datetime) -> datetime:
    return moment.astimezone(timezone.utc).replace(tzinfo=None)


def is_today():
    """
    Filter for tokens in the current queue (created_at is stored as naive UTC).
    Queues restart at midnight IST, but Dean tokens taken after the 5 PM close
    stay for the next day.
    """
    midnight = now_ist().replace(hour=0, minute=0, second=0, microsecond=0)
    last_close = midnight - timedelta(hours=7)  # 5 PM yesterday
    return or_(
        TokenRecord.created_at >= _utc(midnight),
        and_(TokenRecord.service_id == "dean", TokenRecord.created_at >= _utc(last_close)),
    )
