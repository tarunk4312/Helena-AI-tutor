"""Time helpers shared by database models and services."""
from datetime import UTC, datetime


def utc_now() -> datetime:
    """Return naive UTC to preserve the existing SQLite DateTime contract."""
    return datetime.now(UTC).replace(tzinfo=None)
