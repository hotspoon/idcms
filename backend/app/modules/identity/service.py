from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from threading import BoundedSemaphore
from uuid import UUID, uuid4

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy.orm import Session, sessionmaker

from app.modules.audit.service import append_auth_event
from app.modules.identity.models import AuthSession
from app.modules.identity.repository import IdentityRepository
from app.modules.identity.schemas import Actor

ACCESS_LIFETIME = timedelta(minutes=15)
REFRESH_LIFETIME = timedelta(hours=8)
HASHER = PasswordHasher()
HASH_SLOTS = BoundedSemaphore(2)


def utc_now() -> datetime:
    return datetime.now(UTC)


def digest(raw: str) -> str:
    return sha256(raw.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class IssuedTokens:
    access: str
    refresh: str
    access_seconds: int
    refresh_seconds: int


class AuthService:
    def __init__(self, sessions: sessionmaker[Session], clock: Callable[[], datetime]) -> None:
        self.sessions = sessions
        self.clock = clock
        self.dummy_hash = HASHER.hash(token_urlsafe(32))

    def now(self) -> datetime:
        instant = self.clock()
        if instant.tzinfo is None or instant.utcoffset() is None:
            raise ValueError("Authentication clock must be timezone-aware")
        return instant.astimezone(UTC).replace(tzinfo=None)

    def login(self, username: str, password: str, trace_id: UUID) -> IssuedTokens | None:
        # Expensive verification is bounded and occurs outside a database transaction.
        with self.sessions() as session:
            user = IdentityRepository(session).user_by_name(username)
            user_id = user.id if user else None
            stored_hash = user.password_hash if user and user.password_hash else self.dummy_hash
        with HASH_SLOTS:
            try:
                verified = HASHER.verify(stored_hash, password)
            except (VerificationError, InvalidHashError):
                verified = False
        now = self.now()
        with self.sessions.begin() as session:
            repo = IdentityRepository(session)
            current = repo.user_by_name(username)
            if (
                not verified
                or current is None
                or current.id != user_id
                or not current.enabled
                or not current.password_hash
                or current.password_hash != stored_hash
            ):
                append_auth_event(
                    session,
                    now=now,
                    trace_id=trace_id,
                    action="LOGIN",
                    actor_id=None,
                    session_id=None,
                    outcome="DENIED",
                )
                return None
            access, refresh = token_urlsafe(32), token_urlsafe(32)
            record = AuthSession(
                id=uuid4(),
                user_id=current.id,
                access_hash=digest(access),
                refresh_hash=digest(refresh),
                issued_at=now,
                access_expires_at=now + ACCESS_LIFETIME,
                refresh_expires_at=now + REFRESH_LIFETIME,
            )
            session.add(record)
            append_auth_event(
                session,
                now=now,
                trace_id=trace_id,
                action="LOGIN",
                actor_id=current.id,
                session_id=record.id,
                outcome="SUCCESS",
            )
            return IssuedTokens(
                access,
                refresh,
                int(ACCESS_LIFETIME.total_seconds()),
                int(REFRESH_LIFETIME.total_seconds()),
            )

    def me(self, access: str) -> Actor | None:
        with self.sessions() as session:
            repo = IdentityRepository(session)
            auth = repo.by_access(digest(access), self.now())
            return repo.active_actor(auth.user_id) if auth else None

    def refresh(self, raw: str, trace_id: UUID) -> IssuedTokens | None:
        now = self.now()
        with self.sessions.begin() as session:
            repo = IdentityRepository(session)
            auth = repo.by_refresh(digest(raw), now)
            if auth is not None and repo.active_actor(auth.user_id) is not None:
                access, refresh = token_urlsafe(32), token_urlsafe(32)
                expires = min(now + ACCESS_LIFETIME, auth.refresh_expires_at)
                if repo.rotate(auth, digest(access), digest(refresh), expires, now):
                    append_auth_event(
                        session,
                        now=now,
                        trace_id=trace_id,
                        action="REFRESH",
                        actor_id=auth.user_id,
                        session_id=auth.id,
                        outcome="SUCCESS",
                    )
                    return IssuedTokens(
                        access,
                        refresh,
                        int((expires - now).total_seconds()),
                        int((auth.refresh_expires_at - now).total_seconds()),
                    )
            append_auth_event(
                session,
                now=now,
                trace_id=trace_id,
                action="REFRESH",
                actor_id=None,
                session_id=None,
                outcome="DENIED",
            )
            return None

    def logout(self, raw: str | None, access: str | None, trace_id: UUID) -> None:
        now = self.now()
        with self.sessions.begin() as session:
            repo = IdentityRepository(session)
            auth = repo.by_refresh(digest(raw), now) if raw else None
            if auth is None and access:
                auth = repo.by_access(digest(access), now)
            if auth and repo.revoke(auth, now):
                append_auth_event(
                    session,
                    now=now,
                    trace_id=trace_id,
                    action="LOGOUT",
                    actor_id=auth.user_id,
                    session_id=auth.id,
                    outcome="SUCCESS",
                )
