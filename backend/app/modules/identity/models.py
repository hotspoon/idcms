from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    Unicode,
    Uuid,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import UTC_DATETIME, Base


class RoleCode(StrEnum):
    COLLECTOR = "COLLECTOR"
    TEAM_SUPERVISOR = "TEAM_SUPERVISOR"
    RULE_MAKER = "RULE_MAKER"
    RULE_CHECKER = "RULE_CHECKER"
    APPROVAL_OFFICER = "APPROVAL_OFFICER"
    DATA_OPERATOR = "DATA_OPERATOR"
    AUDITOR = "AUDITOR"
    PLATFORM_ADMIN = "PLATFORM_ADMIN"


class AppUser(Base):
    __tablename__ = "app_user"
    __table_args__ = (
        CheckConstraint("capacity >= 0", name="capacity"),
        CheckConstraint("row_version >= 1", name="version"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    external_subject: Mapped[str] = mapped_column(Unicode(128), unique=True)
    username: Mapped[str] = mapped_column(Unicode(64), unique=True)
    password_hash: Mapped[str | None] = mapped_column(Unicode(512))
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=true())
    capacity: Mapped[int] = mapped_column(Integer, server_default="0")
    row_version: Mapped[int] = mapped_column(BigInteger, server_default="1")
    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    updated_at: Mapped[datetime] = mapped_column(UTC_DATETIME)


class Role(Base):
    __tablename__ = "role"
    __table_args__ = (
        CheckConstraint(
            "code IN ('COLLECTOR', 'TEAM_SUPERVISOR', 'RULE_MAKER', 'RULE_CHECKER', "
            "'APPROVAL_OFFICER', 'DATA_OPERATOR', 'AUDITOR', 'PLATFORM_ADMIN')",
            name="code",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    code: Mapped[str] = mapped_column(Unicode(32), unique=True)


class UserRole(Base):
    __tablename__ = "user_role"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id"), primary_key=True)
    role_id: Mapped[UUID] = mapped_column(ForeignKey("role.id"), primary_key=True)


class Team(Base):
    __tablename__ = "team"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    code: Mapped[str] = mapped_column(Unicode(64), unique=True)
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=true())
    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    updated_at: Mapped[datetime] = mapped_column(UTC_DATETIME)


class TeamMember(Base):
    __tablename__ = "team_member"

    team_id: Mapped[UUID] = mapped_column(ForeignKey("team.id"), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id"), primary_key=True, index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=true())


class AuthSession(Base):
    __tablename__ = "auth_session"
    __table_args__ = (
        CheckConstraint("row_version >= 1", name="version"),
        CheckConstraint("access_expires_at <= refresh_expires_at", name="expiry"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id"), index=True)
    access_hash: Mapped[str] = mapped_column(Unicode(64), unique=True)
    refresh_hash: Mapped[str] = mapped_column(Unicode(64), unique=True)
    issued_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    access_expires_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    refresh_expires_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    revoked_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
    row_version: Mapped[int] = mapped_column(BigInteger, server_default="1")
