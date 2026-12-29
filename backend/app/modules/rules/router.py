from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from app.core.errors import problem_response
from app.modules.identity.models import RoleCode
from app.modules.identity.repository import IdentityRepository
from app.modules.identity.router import Credentials, access_token, service, unauthorized
from app.modules.identity.service import digest
from app.modules.rules.models import RuleVersion
from app.modules.rules.schemas import (
    RuleActivateRequest,
    RuleDecisionRequest,
    RuleDraftRequest,
    RuleResponse,
)
from app.modules.rules.service import RuleConflict, activate, approve, create_draft, submit

router = APIRouter(
    prefix="/api/v1/rule-versions",
    responses={
        401: problem_response("Authentication required"),
        403: problem_response("Forbidden"),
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


def response(row: RuleVersion) -> RuleResponse:
    return RuleResponse.model_validate(row)


@router.get("", response_model=list[RuleResponse])
def list_rules(request: Request, credentials: Credentials) -> list[RuleResponse]:
    actor = actor_for(request, credentials)
    if not {RoleCode.RULE_MAKER, RoleCode.RULE_CHECKER, RoleCode.AUDITOR}.intersection(actor.roles):
        raise HTTPException(status_code=403)
    with service(request).sessions() as session:
        return [
            response(row)
            for row in session.scalars(
                select(RuleVersion).order_by(RuleVersion.rule_code, RuleVersion.version_no)
            ).all()
        ]


@router.post("", response_model=RuleResponse, status_code=201)
def draft(payload: RuleDraftRequest, request: Request, credentials: Credentials) -> RuleResponse:
    actor = actor_for(request, credentials)
    require(actor, RoleCode.RULE_MAKER)
    with service(request).sessions.begin() as session:
        return response(
            create_draft(
                session, actor.id, payload.rule_code, payload.payload, service(request).now()
            )
        )


@router.post("/{rule_id}/submit", response_model=RuleResponse)
def submit_rule(
    rule_id: UUID, payload: RuleDecisionRequest, request: Request, credentials: Credentials
) -> RuleResponse:
    actor = actor_for(request, credentials)
    require(actor, RoleCode.RULE_MAKER)
    try:
        with service(request).sessions.begin() as session:
            return response(
                submit(session, actor.id, rule_id, payload.expected_version, service(request).now())
            )
    except RuleConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/{rule_id}/approve", response_model=RuleResponse)
def approve_rule(
    rule_id: UUID, payload: RuleDecisionRequest, request: Request, credentials: Credentials
) -> RuleResponse:
    actor = actor_for(request, credentials)
    require(actor, RoleCode.RULE_CHECKER)
    try:
        with service(request).sessions.begin() as session:
            return response(
                approve(
                    session, actor.id, rule_id, payload.expected_version, service(request).now()
                )
            )
    except RuleConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/{rule_id}/activate", response_model=RuleResponse)
def activate_rule(
    rule_id: UUID, payload: RuleActivateRequest, request: Request, credentials: Credentials
) -> RuleResponse:
    actor = actor_for(request, credentials)
    require(actor, RoleCode.RULE_CHECKER)
    try:
        with service(request).sessions.begin() as session:
            return response(
                activate(session, actor.id, rule_id, payload.effective_from, service(request).now())
            )
    except RuleConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
