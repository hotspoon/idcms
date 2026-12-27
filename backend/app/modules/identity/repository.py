from datetime import datetime
from uuid import UUID

from sqlalchemy import select, true, update
from sqlalchemy.orm import Session

from app.modules.identity.models import (
    AppUser,
    AuthSession,
    Role,
    RoleCode,
    Team,
    TeamMember,
    UserRole,
)
from app.modules.identity.schemas import Actor


def active_team_query(user_id: UUID):
    # SQL Server BIT accepts equality, not the SQLite-specific "IS 1" form.
    return (
        select(Team.id)
        .join(TeamMember, TeamMember.team_id == Team.id)
        .where(
            TeamMember.user_id == user_id,
            TeamMember.enabled == true(),
            Team.enabled == true(),
        )
        .order_by(Team.id)
    )


class IdentityRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def user_by_name(self, username: str) -> AppUser | None:
        return self.session.scalar(select(AppUser).where(AppUser.username == username))

    def active_actor(self, user_id: UUID) -> Actor | None:
        user = self.session.get(AppUser, user_id)
        if user is None or not user.enabled:
            return None
        role_codes = self.session.scalars(
            select(Role.code)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user_id)
            .order_by(Role.code)
        ).all()
        teams = self.session.scalars(active_team_query(user_id)).all()
        try:
            return Actor(
                id=user.id,
                username=user.username,
                roles=[RoleCode(code) for code in role_codes],
                team_ids=list(teams),
            )
        except ValueError:
            return None

    def by_access(self, digest: str, now: datetime) -> AuthSession | None:
        return self.session.scalar(
            select(AuthSession).where(
                AuthSession.access_hash == digest,
                AuthSession.revoked_at.is_(None),
                AuthSession.access_expires_at > now,
            )
        )

    def by_refresh(self, digest: str, now: datetime) -> AuthSession | None:
        return self.session.scalar(
            select(AuthSession).where(
                AuthSession.refresh_hash == digest,
                AuthSession.revoked_at.is_(None),
                AuthSession.refresh_expires_at > now,
            )
        )

    def rotate(
        self, auth: AuthSession, access: str, refresh: str, expires: datetime, now: datetime
    ) -> bool:
        result = self.session.execute(
            update(AuthSession)
            .where(
                AuthSession.id == auth.id,
                AuthSession.row_version == auth.row_version,
                AuthSession.revoked_at.is_(None),
                AuthSession.refresh_expires_at > now,
            )
            .values(
                access_hash=access,
                refresh_hash=refresh,
                access_expires_at=expires,
                row_version=AuthSession.row_version + 1,
            )
            .execution_options(synchronize_session=False)
        )
        return result.rowcount == 1

    def revoke(self, auth: AuthSession, now: datetime) -> bool:
        # A validated logout is terminal even if refresh rotated just before the UPDATE.
        result = self.session.execute(
            update(AuthSession)
            .where(
                AuthSession.id == auth.id,
                AuthSession.revoked_at.is_(None),
            )
            .values(revoked_at=now, row_version=AuthSession.row_version + 1)
            .execution_options(synchronize_session=False)
        )
        return result.rowcount == 1
