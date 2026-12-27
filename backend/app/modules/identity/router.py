from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import problem_response
from app.modules.identity.schemas import AccessResponse, Actor, LoginRequest
from app.modules.identity.service import AuthService, IssuedTokens

router = APIRouter(
    prefix="/api/v1",
    responses={
        401: problem_response("Authentication required"),
        403: problem_response("Forbidden"),
        422: problem_response("Invalid request"),
        503: problem_response("Dependency unavailable"),
    },
)
bearer = HTTPBearer(auto_error=False)
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
COOKIE_NAME = "idcms_refresh"
COOKIE_PATH = "/api/v1/auth"
refresh_bearer = APIKeyCookie(name=COOKIE_NAME, auto_error=False)
RefreshCredential = Annotated[str | None, Depends(refresh_bearer)]
LOCAL_ORIGINS = {"http://127.0.0.1:5173", "http://localhost:5173"}


def csrf(request: Request) -> None:
    # Cookie-backed state changes require an exact browser origin and non-simple header.
    if request.headers.get("origin") not in LOCAL_ORIGINS or (
        request.headers.get("x-idcms-csrf") != "1"
    ):
        raise HTTPException(status_code=403)


def service(request: Request) -> AuthService:
    return request.app.state.auth_service


def token_value(raw: str | None) -> str | None:
    if raw is None or len(raw) != 43 or not raw.isascii():
        return None
    if not all(char.isalnum() or char in "-_" for char in raw):
        return None
    return raw


def access_token(credentials: Credentials) -> str | None:
    return token_value(credentials.credentials) if credentials else None


def unauthorized() -> HTTPException:
    return HTTPException(status_code=401, headers={"WWW-Authenticate": "Bearer"})


def issue(response: Response, tokens: IssuedTokens) -> AccessResponse:
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        COOKIE_NAME,
        tokens.refresh,
        max_age=max(0, tokens.refresh_seconds),
        httponly=True,
        secure=False,
        samesite="strict",
        path=COOKIE_PATH,
    )
    return AccessResponse(access_token=tokens.access, expires_in=tokens.access_seconds)


@router.post("/auth/login", response_model=AccessResponse, dependencies=[Depends(csrf)])
def login(payload: LoginRequest, request: Request, response: Response) -> AccessResponse:
    tokens = service(request).login(
        payload.username, payload.password.get_secret_value(), request.state.trace_id
    )
    if tokens is None:
        raise unauthorized()
    return issue(response, tokens)


@router.post("/auth/refresh", response_model=AccessResponse, dependencies=[Depends(csrf)])
def refresh(request: Request, response: Response, cookie: RefreshCredential) -> AccessResponse:
    raw = token_value(cookie)
    if raw is None:
        raise unauthorized()
    tokens = service(request).refresh(raw, request.state.trace_id)
    if tokens is None:
        raise unauthorized()
    return issue(response, tokens)


@router.post("/auth/logout", status_code=204, dependencies=[Depends(csrf)])
def logout(request: Request, credentials: Credentials, cookie: RefreshCredential) -> Response:
    service(request).logout(token_value(cookie), access_token(credentials), request.state.trace_id)
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH, httponly=True, samesite="strict")
    return response


@router.get("/me", response_model=Actor)
def me(request: Request, response: Response, credentials: Credentials) -> Actor:
    access = access_token(credentials)
    actor = service(request).me(access) if access else None
    if actor is None:
        raise unauthorized()
    response.headers["Cache-Control"] = "no-store"
    return actor
