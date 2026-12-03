"""Response shapes shared by the routes."""

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict


def as_aware(value: datetime) -> datetime:
    """SQLite drops the time zone. All stored times are UTC."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
