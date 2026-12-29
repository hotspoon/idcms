"""Versioned, constrained collection rules."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Integer,
    Unicode,
    UnicodeText,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.mssql import NVARCHAR
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import UTC_DATETIME, Base

JSON_TEXT = UnicodeText().with_variant(NVARCHAR(None), "mssql")


class RuleVersion(Base):
    __tablename__ = "rule_version"
    __table_args__ = (
        UniqueConstraint("rule_code", "version_no"),
        CheckConstraint("version_no >= 1", name="version_no"),
        CheckConstraint(
            "state IN ('DRAFT','SUBMITTED','APPROVED','ACTIVE','REJECTED')", name="state"
        ),
        CheckConstraint("row_version >= 1", name="row_version"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    rule_code: Mapped[str] = mapped_column(Unicode(64))
    version_no: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(Unicode(16))
    payload_json: Mapped[str] = mapped_column(JSON_TEXT)
    payload_hash: Mapped[str] = mapped_column(Unicode(64))
    effective_from: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
    effective_to: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
    created_by: Mapped[UUID] = mapped_column(Uuid)
    submitted_by: Mapped[UUID | None] = mapped_column(Uuid)
    approved_by: Mapped[UUID | None] = mapped_column(Uuid)
    approved_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
    row_version: Mapped[int] = mapped_column(BigInteger, server_default="1")
