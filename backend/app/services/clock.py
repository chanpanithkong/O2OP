"""One source of time, so deadlines can be tested without sleeping, and one definition of the local business day."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

_offset = timedelta(0)  # moved only by tests


def now() -> datetime:
    return datetime.now(timezone.utc) + _offset


def shift(seconds: float) -> None:
    global _offset
    _offset += timedelta(seconds=seconds)


def reset() -> None:
    global _offset
    _offset = timedelta(0)


def local(at: datetime, tz: str = "Asia/Phnom_Penh") -> datetime:
    return at.astimezone(ZoneInfo(tz))


def day_start(at: datetime, tz: str = "Asia/Phnom_Penh") -> datetime:
    """UTC instant of the local midnight that opens the business day containing `at` (SRS 2.3)."""
    return local(at, tz).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
