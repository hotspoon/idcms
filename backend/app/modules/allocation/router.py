from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from app.core.errors import problem_response
from app.modules.allocation.schemas import AllocationRequest, AllocationResponse
from app.modules.allocation.service import AllocationConflict, allocate
from app.modules.cases.models import Account, CaseRecord
from app.modules.identity.models import RoleCode
from app.modules.identity.repository import IdentityRepository
from app.modules.identity.router import Credentials, access_token, service, unauthorized
from app.modules.identity.service import digest

router = APIRouter(
    prefix="/api/v1/allocation",
    responses={
        401: problem_response("Authentication required"),
        403: problem_response("Forbidden"),
    },
)


@router.post("/{case_id}", response_model=AllocationResponse, status_code=201)
def apply(
    case_id: UUID, payload: AllocationRequest, request: Request, credentials: Credentials
) -> AllocationResponse:
    token = access_token(credentials)
    if token is None:
        raise unauthorized()
    auth = service(request)
    now = auth.now()
    with auth.sessions.begin() as session:
        auth_row = IdentityRepository(session).by_access(digest(token), now)
        actor = IdentityRepository(session).active_actor(auth_row.user_id) if auth_row else None
        if actor is None:
            raise unauthorized()
        if RoleCode.TEAM_SUPERVISOR not in actor.roles:
            raise HTTPException(status_code=403)
        team_id = session.scalar(
            select(Account.team_id)
            .join(CaseRecord, CaseRecord.account_id == Account.id)
            .where(CaseRecord.id == case_id)
        )
        if team_id is None or team_id not in actor.team_ids:
            raise HTTPException(status_code=404)
        try:
            row = allocate(session, case_id, payload.collector_ids, now)
        except AllocationConflict as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        return AllocationResponse(
            id=row.id,
            case_id=row.case_id,
            collector_id=row.collector_id,
            assigned_at=row.assigned_at.isoformat(),
            reason=row.reason,
        )
