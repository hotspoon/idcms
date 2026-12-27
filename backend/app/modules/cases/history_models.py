from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Unicode,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import UTC_DATETIME, Base


class CustomerHistory(Base):
    __tablename__ = "customer_history"
    __table_args__ = (
        CheckConstraint("valid_to_utc IS NULL OR valid_to_utc > valid_from_utc", name="interval"),
        Index(
            "ux_customer_history_open",
            "customer_id",
            unique=True,
            sqlite_where=text("valid_to_utc IS NULL"),
            mssql_where=text("valid_to_utc IS NULL"),
        ),
    )

    customer_id: Mapped[UUID] = mapped_column(ForeignKey("customer.id"), primary_key=True)
    valid_from_utc: Mapped[datetime] = mapped_column(UTC_DATETIME, primary_key=True)
    valid_to_utc: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
    change_run_id: Mapped[UUID | None] = mapped_column(Uuid)
    display_initial: Mapped[str] = mapped_column(Unicode(1))
    preferred_language: Mapped[str] = mapped_column(Unicode(16))


class AccountHistory(Base):
    __tablename__ = "account_history"
    __table_args__ = (
        CheckConstraint("valid_to_utc IS NULL OR valid_to_utc > valid_from_utc", name="interval"),
        Index(
            "ux_account_history_open",
            "account_id",
            unique=True,
            sqlite_where=text("valid_to_utc IS NULL"),
            mssql_where=text("valid_to_utc IS NULL"),
        ),
    )

    account_id: Mapped[UUID] = mapped_column(ForeignKey("account.id"), primary_key=True)
    valid_from_utc: Mapped[datetime] = mapped_column(UTC_DATETIME, primary_key=True)
    valid_to_utc: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
    change_run_id: Mapped[UUID | None] = mapped_column(Uuid)
    customer_id: Mapped[UUID] = mapped_column(ForeignKey("customer.id"))
    team_id: Mapped[UUID] = mapped_column(ForeignKey("team.id"))
    product_code: Mapped[str] = mapped_column(Unicode(32))
    currency: Mapped[str] = mapped_column(Unicode(3))
    status: Mapped[str] = mapped_column(Unicode(32))


class TeamMemberHistory(Base):
    __tablename__ = "team_member_history"
    __table_args__ = (
        ForeignKeyConstraint(
            ["team_id", "user_id"], ["team_member.team_id", "team_member.user_id"]
        ),
        CheckConstraint("valid_to_utc IS NULL OR valid_to_utc > valid_from_utc", name="interval"),
        Index(
            "ux_team_member_history_open",
            "team_id",
            "user_id",
            unique=True,
            sqlite_where=text("valid_to_utc IS NULL"),
            mssql_where=text("valid_to_utc IS NULL"),
        ),
    )

    team_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    valid_from_utc: Mapped[datetime] = mapped_column(UTC_DATETIME, primary_key=True)
    valid_to_utc: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
    change_run_id: Mapped[UUID | None] = mapped_column(Uuid)
    enabled: Mapped[bool] = mapped_column(Boolean)
