from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import AwareDatetime

from app.core.errors import problem_response
from app.modules.cases.schemas import CaseHistory, CasePage, CaseSummary
from app.modules.cases.service import CaseAccessError, read_cases
from app.modules.identity.router import Credentials, access_token, service, unauthorized

router = APIRouter(
    prefix="/api/v1/cases",
    responses={
        401: problem_response("Authentication required"),
        403: problem_response("Forbidden"),
        404: problem_response("Not found"),
        422: problem_response("Invalid request"),
        503: problem_response("Dependency unavailable"),
    },
)


def load(request: Request, response: Response, credentials: Credentials, **kwargs):
    token = access_token(credentials)
    if token is None:
        raise unauthorized()
    try:
        result = read_cases(service(request), token, request.state.trace_id, **kwargs)
    except CaseAccessError as error:
        if error.status == 401:
            raise unauthorized() from error
        raise HTTPException(status_code=error.status) from error
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("", response_model=CasePage)
def list_cases(
    request: Request,
    response: Response,
    credentials: Credentials,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    cursor: UUID | None = None,
    status: Literal["OPEN", "CURED"] | None = None,
):
    return load(request, response, credentials, limit=limit, cursor=cursor, status=status)


@router.get("/{case_id}", response_model=CaseSummary)
def get_case(case_id: UUID, request: Request, response: Response, credentials: Credentials):
    return load(request, response, credentials, case_id=case_id)


@router.get("/{case_id}/history", response_model=CaseHistory)
def case_history(
    case_id: UUID,
    as_of: AwareDatetime,
    request: Request,
    response: Response,
    credentials: Credentials,
):
    return load(request, response, credentials, case_id=case_id, as_of=as_of)
