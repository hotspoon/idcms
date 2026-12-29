from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from app.core.errors import problem_response
from app.modules.approvals.service import ApprovalConflict, decide, request_settlement
from app.modules.cases.models import Assignment, CaseRecord
from app.modules.identity.models import RoleCode
from app.modules.identity.repository import IdentityRepository
from app.modules.identity.router import Credentials, access_token, service, unauthorized
from app.modules.identity.service import digest
from app.modules.ptp.models import PromiseToPay
from app.modules.ptp.schemas import (
    DecisionRequest,
    PaymentMatchRequest,
    PtpCreateRequest,
    PtpResponse,
    SettlementRequest,
    SettlementResponse,
)
from app.modules.ptp.service import PtpConflict, create_promise, match_payment

router = APIRouter(
    prefix="/api/v1",
    responses={
        401: problem_response("Authentication required"),
        403: problem_response("Forbidden"),
        409: problem_response("Conflict"),
    },
)


def actor_for(request: Request, credentials: Credentials):
    token = access_token(credentials)
    if token is None:
        raise unauthorized()
    auth = service(request)
    with auth.sessions() as session:
        auth_row = IdentityRepository(session).by_access(digest(token), auth.now())
        actor = IdentityRepository(session).active_actor(auth_row.user_id) if auth_row else None
    if actor is None:
        raise unauthorized()
    return actor


def require(actor, role: RoleCode) -> None:
    if role not in actor.roles:
        raise HTTPException(status_code=403)


@router.post("/cases/{case_id}/ptp", response_model=PtpResponse, status_code=201)
def create_case_ptp(
    case_id: UUID, payload: PtpCreateRequest, request: Request, credentials: Credentials
) -> PtpResponse:
    actor = actor_for(request, credentials)
    require(actor, RoleCode.COLLECTOR)
    auth = service(request)
    try:
        with auth.sessions.begin() as session:
            visible = session.scalar(
                select(Assignment.id).where(
                    Assignment.case_id == case_id,
                    Assignment.collector_id == actor.id,
                    Assignment.ended_at.is_(None),
                )
            )
            if (
                visible is None
                or session.scalar(
                    select(CaseRecord.id).where(
                        CaseRecord.id == case_id, CaseRecord.status == "OPEN"
                    )
                )
                is None
            ):
                raise HTTPException(status_code=404)
            row = create_promise(
                session, case_id, actor.id, payload.amount_aed, payload.due_date, auth.now()
            )
            return PtpResponse(
                id=row.id,
                case_id=row.case_id,
                collector_id=row.collector_id,
                amount_aed=str(row.amount_aed),
                due_date=row.due_date,
                status=row.status,
            )
    except PtpConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/ptp/{promise_id}/match", response_model=PtpResponse)
def match_ptp(
    promise_id: UUID, payload: PaymentMatchRequest, request: Request, credentials: Credentials
) -> PtpResponse:
    actor = actor_for(request, credentials)
    require(actor, RoleCode.DATA_OPERATOR)
    auth = service(request)
    try:
        with auth.sessions.begin() as session:
            match_payment(session, payload.payment_id, promise_id, payload.amount_aed, auth.now())
            row = session.get(PromiseToPay, promise_id)
            assert row is not None
            return PtpResponse(
                id=row.id,
                case_id=row.case_id,
                collector_id=row.collector_id,
                amount_aed=str(row.amount_aed),
                due_date=row.due_date,
                status=row.status,
            )
    except PtpConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/settlement-requests", response_model=SettlementResponse, status_code=201)
def create_settlement(
    payload: SettlementRequest, request: Request, credentials: Credentials
) -> SettlementResponse:
    actor = actor_for(request, credentials)
    require(actor, RoleCode.TEAM_SUPERVISOR)
    auth = service(request)
    with auth.sessions.begin() as session:
        row = request_settlement(session, payload.case_id, actor.id, payload.amount_aed, auth.now())
        return SettlementResponse(
            id=row.id,
            case_id=row.case_id,
            requested_by=row.requested_by,
            decided_by=row.decided_by,
            amount_aed=str(row.amount_aed),
            status=row.status,
        )


@router.post("/settlement-requests/{request_id}/decide", response_model=SettlementResponse)
def decide_settlement(
    request_id: UUID, payload: DecisionRequest, request: Request, credentials: Credentials
) -> SettlementResponse:
    actor = actor_for(request, credentials)
    require(actor, RoleCode.APPROVAL_OFFICER)
    auth = service(request)
    try:
        with auth.sessions.begin() as session:
            row = decide(session, request_id, actor.id, payload.approve, auth.now())
            return SettlementResponse(
                id=row.id,
                case_id=row.case_id,
                requested_by=row.requested_by,
                decided_by=row.decided_by,
                amount_aed=str(row.amount_aed),
                status=row.status,
            )
    except ApprovalConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
