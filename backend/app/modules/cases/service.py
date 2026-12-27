from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.modules.audit.models import AuditEvent
from app.modules.cases.repository import CaseRepository
from app.modules.cases.schemas import CasePage, CaseSummary
from app.modules.identity.models import RoleCode
from app.modules.identity.repository import IdentityRepository
from app.modules.identity.service import AuthService, digest

CASE_ROLES = {RoleCode.COLLECTOR, RoleCode.TEAM_SUPERVISOR, RoleCode.AUDITOR}


class CaseAccessError(Exception):
    def __init__(self, status: int) -> None:
        self.status = status


def read_cases(
    auth: AuthService,
    token: str,
    trace_id: UUID,
    *,
    case_id: UUID | None = None,
    limit: int = 25,
    cursor: UUID | None = None,
    status: str | None = None,
) -> CasePage | CaseSummary:
    now = auth.now()
    failure = None
    result = None
    with auth.sessions.begin() as session:
        identity = IdentityRepository(session)
        auth_row = identity.by_access(digest(token), now)
        actor = identity.active_actor(auth_row.user_id) if auth_row else None
        if actor is None:
            failure = 401
        elif not CASE_ROLES.intersection(actor.roles):
            failure = 403
        else:
            repo = CaseRepository(session, actor, now)
            if case_id:
                result = repo.detail(case_id)
            else:
                page = repo.page(limit, cursor, status)
                if page is not None:
                    result = CasePage(items=page[0], next_cursor=page[1])
            if result is None:
                failure = 404
        append_read_audit(session, now, trace_id, actor.id if actor else None, case_id, failure)
    if failure is not None:
        raise CaseAccessError(failure)
    assert result is not None
    return result


def append_read_audit(
    session: Session,
    now: datetime,
    trace_id: UUID,
    actor_id: UUID | None,
    case_id: UUID | None,
    failure: int | None,
) -> None:
    session.add(
        AuditEvent(
            id=uuid4(),
            occurred_at=now,
            actor_type="USER" if actor_id else "ANONYMOUS",
            actor_id=actor_id,
            action="CASE_READ" if case_id else "CASE_LIST",
            entity_type="CASE_RECORD",
            entity_id=case_id,
            outcome="DENIED" if failure is not None else "SUCCESS",
            trace_id=trace_id,
        )
    )
