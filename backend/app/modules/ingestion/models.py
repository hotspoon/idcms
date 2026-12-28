"""Durable file staging; these records are not published domain facts."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    TypeDecorator,
    Unicode,
    UnicodeText,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.mssql import NVARCHAR
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import UTC_DATETIME, Base


class ControlTotal(TypeDecorator):
    """SQLite stores exact decimal text, not lossy binary floating-point aggregates."""

    impl = Numeric(38, 2)
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "sqlite":
            return dialect.type_descriptor(Unicode(42))
        return dialect.type_descriptor(Numeric(38, 2))

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return format(value, ".2f") if dialect.name == "sqlite" else value

    def process_result_value(self, value, dialect):
        return Decimal(value) if value is not None else None


JSON_TEXT = UnicodeText().with_variant(NVARCHAR(None), "mssql")


class JobRun(Base):
    __tablename__ = "job_run"
    __table_args__ = (
        CheckConstraint("sequence_no >= 1", name="sequence"),
        CheckConstraint("ISJSON(manifest_json) = 1", name="manifest_json").ddl_if(dialect="mssql"),
        Index(
            "ux_job_run_pending_window",
            "feed_code",
            "source_system",
            "sequence_no",
            unique=True,
            sqlite_where=text("state = 'RECONCILING'"),
            mssql_where=text("state = 'RECONCILING'"),
        ),
        CheckConstraint(
            "state IN ('VALIDATING','RECONCILING','PUBLISHING','SUCCESS','NEEDS_REVIEW','FAILED')",
            name="state",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    run_key: Mapped[str] = mapped_column(Unicode(64), unique=True)
    feed_code: Mapped[str] = mapped_column(Unicode(32))
    source_system: Mapped[str] = mapped_column(Unicode(32))
    business_date: Mapped[date] = mapped_column(Date)
    sequence_no: Mapped[int] = mapped_column(Integer)
    fingerprint: Mapped[str] = mapped_column(Unicode(64))
    manifest_json: Mapped[str] = mapped_column(JSON_TEXT)
    state: Mapped[str] = mapped_column(Unicode(24))
    parent_run_id: Mapped[UUID | None] = mapped_column(ForeignKey("job_run.id"))
    started_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    ended_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
    row_version: Mapped[int] = mapped_column(BigInteger, server_default="1")


class StagingRow(Base):
    __tablename__ = "staging_row"
    __table_args__ = (
        UniqueConstraint("run_id", "ordinal"),
        CheckConstraint("ISJSON(canonical_payload_json) = 1", name="payload_json").ddl_if(
            dialect="mssql"
        ),
        CheckConstraint("ordinal >= 1", name="ordinal"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("job_run.id"))
    ordinal: Mapped[int] = mapped_column(Integer)
    canonical_payload_json: Mapped[str] = mapped_column(JSON_TEXT)
    payload_hash: Mapped[str] = mapped_column(Unicode(64))


class RejectRecord(Base):
    __tablename__ = "reject_record"
    __table_args__ = (
        UniqueConstraint("run_id", "ordinal", "code"),
        CheckConstraint("ordinal >= 1", name="ordinal"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("job_run.id"))
    ordinal: Mapped[int] = mapped_column(Integer)
    code: Mapped[str] = mapped_column(Unicode(32))


class ReconResult(Base):
    """Preflight controls only; final reconciliation must recheck duplicate/reference facts."""

    __tablename__ = "recon_result"
    __table_args__ = (
        CheckConstraint("expected_count >= 0 AND observed_count >= 0", name="counts"),
        CheckConstraint("valid_count + rejected_count = observed_count", name="partition"),
        CheckConstraint("ISJSON(errors_json) = 1", name="errors_json").ddl_if(dialect="mssql"),
    )

    run_id: Mapped[UUID] = mapped_column(ForeignKey("job_run.id"), primary_key=True)
    expected_count: Mapped[int] = mapped_column(Integer)
    observed_count: Mapped[int] = mapped_column(Integer)
    valid_count: Mapped[int] = mapped_column(Integer)
    rejected_count: Mapped[int] = mapped_column(Integer)
    expected_total: Mapped[Decimal | None] = mapped_column(ControlTotal())
    observed_total: Mapped[Decimal | None] = mapped_column(ControlTotal())
    unknown_amount_count: Mapped[int] = mapped_column(Integer)
    scan_complete: Mapped[bool] = mapped_column(Boolean)
    errors_json: Mapped[str] = mapped_column(JSON_TEXT)


class FeedCheckpoint(Base):
    """Last atomically published sequence for one source feed."""

    __tablename__ = "feed_checkpoint"
    __table_args__ = (CheckConstraint("sequence_no >= 0", name="sequence"),)

    feed_code: Mapped[str] = mapped_column(Unicode(32), primary_key=True)
    source_system: Mapped[str] = mapped_column(Unicode(32), primary_key=True)
    sequence_no: Mapped[int] = mapped_column(Integer, default=0)
    run_id: Mapped[UUID | None] = mapped_column(ForeignKey("job_run.id"))
    updated_at: Mapped[datetime] = mapped_column(UTC_DATETIME)


class FeedLease(Base):
    """Database-backed fencing token for a feed publication worker."""

    __tablename__ = "feed_lease"
    feed_code: Mapped[str] = mapped_column(Unicode(32), primary_key=True)
    source_system: Mapped[str] = mapped_column(Unicode(32), primary_key=True)
    owner_id: Mapped[UUID] = mapped_column(Uuid)
    fencing_token: Mapped[int] = mapped_column(BigInteger, default=1)
    expires_at: Mapped[datetime] = mapped_column(UTC_DATETIME)


class PaymentFact(Base):
    """Immutable, deduplicated payment event published from a verified run."""

    __tablename__ = "payment_fact"
    __table_args__ = (
        UniqueConstraint("source_system", "external_payment_id"),
        CheckConstraint("amount_signed_aed <> 0", name="nonzero"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    source_system: Mapped[str] = mapped_column(Unicode(32))
    external_payment_id: Mapped[str] = mapped_column(Unicode(64))
    external_account_id: Mapped[str] = mapped_column(Unicode(64))
    event_type: Mapped[str] = mapped_column(Unicode(16))
    effective_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    amount_signed_aed: Mapped[Decimal] = mapped_column(Numeric(19, 2))
    reverses_external_payment_id: Mapped[str | None] = mapped_column(Unicode(64))
    source_run_id: Mapped[UUID] = mapped_column(ForeignKey("job_run.id"))
    payload_hash: Mapped[str] = mapped_column(Unicode(64))


class OperationKey(Base):
    """Durable idempotency record for command-style operator actions."""

    __tablename__ = "operation_key"
    __table_args__ = (UniqueConstraint("actor_id", "operation", "key"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id"))
    operation: Mapped[str] = mapped_column(Unicode(64))
    key: Mapped[str] = mapped_column(Unicode(128))
    request_hash: Mapped[str] = mapped_column(Unicode(64))
    run_id: Mapped[UUID | None] = mapped_column(ForeignKey("job_run.id"))
    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME)


class OperationalAlert(Base):
    __tablename__ = "operational_alert"
    __table_args__ = (UniqueConstraint("run_id", "code"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("job_run.id"))
    severity: Mapped[str] = mapped_column(Unicode(16))
    code: Mapped[str] = mapped_column(Unicode(64))
    message: Mapped[str] = mapped_column(Unicode(256))
    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    acknowledged_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
