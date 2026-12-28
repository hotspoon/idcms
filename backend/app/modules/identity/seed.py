"""Explicit local synthetic identity provisioning; passwords are entered, never printed."""

import argparse
import sys
from datetime import UTC, datetime
from getpass import getpass
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.db import build_engine
from app.modules.audit.models import AuditEvent
from app.modules.cases.history_models import TeamMemberHistory
from app.modules.identity.models import AppUser, Role, RoleCode, Team, TeamMember, UserRole
from app.modules.identity.service import HASHER

USERS: dict[str, tuple[RoleCode, str | None]] = {
    "collector-a": (RoleCode.COLLECTOR, "TEAM-A"),
    "collector-b": (RoleCode.COLLECTOR, "TEAM-B"),
    "supervisor-a": (RoleCode.TEAM_SUPERVISOR, "TEAM-A"),
    "auditor": (RoleCode.AUDITOR, None),
    "data-operator": (RoleCode.DATA_OPERATOR, None),
    "platform-admin": (RoleCode.PLATFORM_ADMIN, None),
}


def fixture_id(key: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"idcms:synthetic:{key}")


def seed_identity(session: Session, username: str, password_hash: str, now: datetime) -> bool:
    role_code, team_code = USERS[username]
    if session.scalar(select(AppUser).where(AppUser.username == username)) is not None:
        return False
    for code in RoleCode:
        existing = session.scalar(select(Role).where(Role.code == code))
        if existing is None:
            session.add(Role(id=fixture_id(f"role:{code}"), code=code))
        elif existing.id != fixture_id(f"role:{code}"):
            raise ValueError("Existing role does not match deterministic fixture")
    team_id = None
    if team_code:
        team_id = fixture_id(f"team:{team_code}")
        team = session.scalar(select(Team).where(Team.code == team_code))
        if team is None:
            session.add(Team(id=team_id, code=team_code, created_at=now, updated_at=now))
        elif team.id != team_id or not team.enabled:
            raise ValueError("Existing team does not match enabled fixture")
    user_id = fixture_id(f"user:{username}")
    session.add(
        AppUser(
            id=user_id,
            external_subject=f"fixture:{username}",
            username=username,
            password_hash=password_hash,
            created_at=now,
            updated_at=now,
        )
    )
    session.flush()
    session.add(UserRole(user_id=user_id, role_id=fixture_id(f"role:{role_code}")))
    if team_id:
        session.add(TeamMember(team_id=team_id, user_id=user_id))
        session.flush()
        session.add(
            TeamMemberHistory(team_id=team_id, user_id=user_id, valid_from_utc=now, enabled=True)
        )
    trace = uuid4()
    for action, entity_type, entity_id in (
        ("DEMO_IDENTITY_CREATED", "APP_USER", user_id),
        ("ROLE_GRANTED", "ROLE", fixture_id(f"role:{role_code}")),
        *([("TEAM_MEMBER_CREATED", "TEAM", team_id)] if team_id else []),
    ):
        session.add(
            AuditEvent(
                id=uuid4(),
                occurred_at=now,
                actor_type="LOCAL_SEED",
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                outcome="SUCCESS",
                trace_id=trace,
                reason="synthetic fixture",
                masked_after=f'{{"user_id":"{user_id}"}}',
            )
        )
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("username", choices=sorted(USERS))
    args = parser.parse_args()
    settings = Settings()
    if settings.database_url == "sqlite+pysqlite:///:memory:":
        parser.error("Select the persistent offline database URL and run migrations first.")
    engine = build_engine(settings)
    try:
        sessions = sessionmaker(engine)
        with sessions() as session:
            if session.scalar(select(AppUser).where(AppUser.username == args.username)):
                print("Synthetic identity already exists; no credential or grant changed.")
                return
        if not sys.stdin.isatty():
            parser.error("Interactive terminal required; password must not be supplied via pipe.")
        password = getpass("Choose a unique synthetic password (12–128 characters): ")
        if not 12 <= len(password) <= 128 or password != getpass("Confirm password: "):
            parser.error("Password length or confirmation is invalid.")
        encoded = HASHER.hash(password)
        with sessions.begin() as session:
            created = seed_identity(
                session, args.username, encoded, datetime.now(UTC).replace(tzinfo=None)
            )
        print("Synthetic identity created." if created else "Already exists; unchanged.")
    except (SQLAlchemyError, ValueError):
        parser.exit(
            1, "Unable to provision synthetic identity. Verify migration and fixture state.\n"
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
