from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import Settings
from app.core.db import build_engine, check_database


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class Problem(BaseModel):
    type: str
    title: str
    status: int
    detail: str
    code: str
    trace_id: str


def problem(status: int, code: str, title: str, detail: str) -> JSONResponse:
    payload = Problem(
        type=f"urn:idcms:problem:{code.lower().replace('_', '-')}",
        title=title,
        status=status,
        detail=detail,
        code=code,
        trace_id=str(uuid4()),
    )
    return JSONResponse(
        status_code=status,
        content=payload.model_dump(),
        media_type="application/problem+json",
    )


def create_app(
    settings: Settings | None = None,
    readiness_check: Callable[[], bool] | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        config = settings if settings is not None else Settings()
        engine = build_engine(config)
        application.state.readiness_check = (
            readiness_check if readiness_check is not None else lambda: check_database(engine)
        )
        try:
            yield
        finally:
            engine.dispose()

    application = FastAPI(
        title="IDCMS API",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )

    @application.exception_handler(StarletteHTTPException)
    async def http_error(_request: Request, error: StarletteHTTPException) -> JSONResponse:
        response = problem(
            error.status_code,
            "HTTP_ERROR",
            "Request failed",
            "The requested operation is unavailable.",
        )
        if error.headers:
            response.headers.update(error.headers)
        return response

    @application.get("/api/v1/health/live", response_model=Health)
    def live() -> Health:
        return Health()

    @application.get(
        "/api/v1/health/ready",
        response_model=Health,
        responses={
            503: {
                "description": "Dependency unavailable",
                "content": {"application/problem+json": {"schema": Problem.model_json_schema()}},
            }
        },
    )
    def ready(request: Request) -> Health | JSONResponse:
        try:
            if request.app.state.readiness_check():
                return Health()
        except SQLAlchemyError:
            pass
        return problem(503, "NOT_READY", "Not ready", "A required dependency is unavailable.")

    return application


app = create_app()
