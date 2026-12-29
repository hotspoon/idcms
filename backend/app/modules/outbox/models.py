from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, Integer, Unicode, UnicodeText, Uuid
from sqlalchemy.dialects.mssql import NVARCHAR
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import UTC_DATETIME, Base

JSON_TEXT = UnicodeText().with_variant(NVARCHAR(None), "mssql")


class OutboxEvent(Base):
    __tablename__ = "outbox_event"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    event_type: Mapped[str] = mapped_column(Unicode(64))
    aggregate_type: Mapped[str] = mapped_column(Unicode(64))
    aggregate_id: Mapped[UUID] = mapped_column(Uuid)
    payload_json: Mapped[str] = mapped_column(JSON_TEXT)
    available_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    delivered_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
    attempts: Mapped[int] = mapped_column(Integer, server_default="0")
    last_error: Mapped[str | None] = mapped_column(Unicode(256))
    row_version: Mapped[int] = mapped_column(BigInteger, server_default="1")
