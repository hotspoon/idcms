from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, Integer, Unicode, UnicodeText, Uuid
from sqlalchemy.dialects.mssql import NVARCHAR
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import UTC_DATETIME, Base


class AuditEvent(Base):
    __tablename__ = "audit_event"
    __table_args__ = (
        CheckConstraint(
            "masked_before IS NULL OR ISJSON(masked_before) = 1", name="before_json"
        ).ddl_if(dialect="mssql"),
        CheckConstraint(
            "masked_after IS NULL OR ISJSON(masked_after) = 1", name="after_json"
        ).ddl_if(dialect="mssql"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    actor_type: Mapped[str] = mapped_column(Unicode(32))
    actor_id: Mapped[UUID | None] = mapped_column(Uuid)
    action: Mapped[str] = mapped_column(Unicode(64))
    entity_type: Mapped[str] = mapped_column(Unicode(32))
    entity_id: Mapped[UUID | None] = mapped_column(Uuid)
    outcome: Mapped[str] = mapped_column(Unicode(32))
    trace_id: Mapped[UUID] = mapped_column(Uuid)
    run_id: Mapped[UUID | None] = mapped_column(Uuid)
    masked_before: Mapped[str | None] = mapped_column(
        UnicodeText().with_variant(NVARCHAR(None), "mssql")
    )
    masked_after: Mapped[str | None] = mapped_column(
        UnicodeText().with_variant(NVARCHAR(None), "mssql")
    )
    reason: Mapped[str | None] = mapped_column(Unicode(128))
    schema_version: Mapped[int] = mapped_column(Integer, server_default="1")
