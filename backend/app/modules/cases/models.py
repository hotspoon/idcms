from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    Unicode,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import UTC_DATETIME, Base


class Customer(Base):
    __tablename__ = "customer"
    __table_args__ = (
        UniqueConstraint("source_system", "external_customer_id"),
        CheckConstraint("row_version >= 1", name="version"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    source_system: Mapped[str] = mapped_column(Unicode(32))
    external_customer_id: Mapped[str] = mapped_column(Unicode(64))
    display_name: Mapped[str] = mapped_column(Unicode(128))
    preferred_language: Mapped[str] = mapped_column(Unicode(16))
    row_version: Mapped[int] = mapped_column(BigInteger, server_default="1")


class Account(Base):
    __tablename__ = "account"
    __table_args__ = (
        UniqueConstraint("source_system", "external_account_id"),
        CheckConstraint("currency = 'AED'", name="currency"),
        CheckConstraint("row_version >= 1", name="version"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    customer_id: Mapped[UUID] = mapped_column(ForeignKey("customer.id"))
    team_id: Mapped[UUID] = mapped_column(ForeignKey("team.id"), index=True)
    source_system: Mapped[str] = mapped_column(Unicode(32))
    external_account_id: Mapped[str] = mapped_column(Unicode(64))
    product_code: Mapped[str] = mapped_column(Unicode(32))
    currency: Mapped[str] = mapped_column(Unicode(3), server_default="AED")
    status: Mapped[str] = mapped_column(Unicode(32))
    row_version: Mapped[int] = mapped_column(BigInteger, server_default="1")


class LoanSnapshot(Base):
    __tablename__ = "loan_snapshot"
    __table_args__ = (
        UniqueConstraint("account_id", "report_date", "source_revision"),
        UniqueConstraint("account_id", "id", name="uq_snapshot_account_id"),
        CheckConstraint("source_revision >= 1", name="revision"),
        CheckConstraint(
            "overdue_amount >= 0 AND outstanding_amount >= 0 AND dpd >= 0", name="amounts"
        ),
        CheckConstraint(
            "(overdue_amount = 0 AND dpd = 0) OR "
            "(overdue_amount > 0 AND oldest_unpaid_due_date IS NOT NULL "
            "AND oldest_unpaid_due_date <= report_date)",
            name="due_date",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    account_id: Mapped[UUID] = mapped_column(ForeignKey("account.id"))
    report_date: Mapped[date] = mapped_column(Date)
    source_revision: Mapped[int] = mapped_column(Integer)
    oldest_unpaid_due_date: Mapped[date | None] = mapped_column(Date)
    overdue_amount: Mapped[Decimal] = mapped_column(Numeric(19, 2))
    outstanding_amount: Mapped[Decimal] = mapped_column(Numeric(19, 2))
    dpd: Mapped[int] = mapped_column(Integer)
    # Fixture provenance until the P2 job registry exists.
    source_run_id: Mapped[UUID] = mapped_column(Uuid)
    received_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    payload_hash: Mapped[str] = mapped_column(Unicode(64))


class CaseRecord(Base):
    __tablename__ = "case_record"
    __table_args__ = (
        ForeignKeyConstraint(
            ["account_id", "snapshot_id"], ["loan_snapshot.account_id", "loan_snapshot.id"]
        ),
        CheckConstraint(
            "(status = 'OPEN' AND closed_at IS NULL) OR "
            "(status = 'CURED' AND closed_at IS NOT NULL AND closed_at >= opened_at)",
            name="lifecycle",
        ),
        CheckConstraint("row_version >= 1", name="version"),
        Index(
            "ux_case_open",
            "account_id",
            unique=True,
            sqlite_where=text("closed_at IS NULL"),
            mssql_where=text("closed_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    account_id: Mapped[UUID] = mapped_column(ForeignKey("account.id"))
    snapshot_id: Mapped[UUID] = mapped_column(Uuid)
    opened_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    closed_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
    status: Mapped[str] = mapped_column(Unicode(16))
    row_version: Mapped[int] = mapped_column(BigInteger, server_default="1")


class Assignment(Base):
    __tablename__ = "assignment"
    __table_args__ = (
        CheckConstraint("ended_at IS NULL OR ended_at >= assigned_at", name="interval"),
        Index(
            "ux_assignment_active",
            "case_id",
            unique=True,
            sqlite_where=text("ended_at IS NULL"),
            mssql_where=text("ended_at IS NULL"),
        ),
        Index("ix_assignment_load", "collector_id", "ended_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    case_id: Mapped[UUID] = mapped_column(ForeignKey("case_record.id"))
    collector_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id"))
    assigned_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    ended_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
    reason: Mapped[str] = mapped_column(Unicode(128))
