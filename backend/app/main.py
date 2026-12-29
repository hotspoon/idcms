from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import Settings
from app.core.db import build_engine, check_database
from app.core.errors import problem, problem_response
from app.modules.allocation.router import router as allocation_router
from app.modules.cases.router import router as cases_router
from app.modules.identity.router import router as identity_router
from app.modules.identity.service import AuthService, utc_now
from app.modules.ingestion.router import router as ingestion_router
from app.modules.ptp.router import router as ptp_router
from app.modules.rules.router import router as rules_router


class Health(BaseModel):
    status: Literal["ok"] = "ok"


def create_app(
    settings: Settings | None = None,
    readiness_check: Callable[[], bool] | None = None,
    clock: Callable[[], datetime] = utc_now,
    *,
    test_engine: Engine | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        config = settings if settings is not None else Settings()
        if test_engine is not None and config.app_env != "test":
            raise ValueError("Engine injection is restricted to explicit test mode")
        engine = test_engine if test_engine is not None else build_engine(config)
        application.state.db_sessions = sessionmaker(engine)
        application.state.auth_service = AuthService(application.state.db_sessions, clock)
        required_revision = (
            None
            if test_engine is None and config.database_url == "sqlite+pysqlite:///:memory:"
            else "0010_ptp_approvals"
        )
        application.state.readiness_check = (
            readiness_check
            if readiness_check is not None
            else lambda: check_database(engine, required_revision=required_revision)
        )
        try:
            yield
        finally:
            if test_engine is None:
                engine.dispose()

    application = FastAPI(
        title="IDCMS API",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )

    @application.middleware("http")
    async def correlation(request: Request, call_next):
        request.state.trace_id = uuid4()
        response = await call_next(request)
        response.headers["X-Trace-ID"] = str(request.state.trace_id)
        return response

    @application.exception_handler(StarletteHTTPException)
    async def http_error(_request: Request, error: StarletteHTTPException) -> JSONResponse:
        response = problem(
            error.status_code,
            "HTTP_ERROR",
            "Request failed",
            "The requested operation is unavailable.",
            _request.state.trace_id,
        )
        if error.headers:
            response.headers.update(error.headers)
        return response

    @application.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, _error: RequestValidationError) -> JSONResponse:
        return problem(
            422,
            "INVALID_REQUEST",
            "Invalid request",
            "Check the request fields.",
            _request.state.trace_id,
        )

    @application.exception_handler(SQLAlchemyError)
    async def database_error(_request: Request, _error: SQLAlchemyError) -> JSONResponse:
        return problem(
            503,
            "NOT_READY",
            "Not ready",
            "A required dependency is unavailable.",
            _request.state.trace_id,
        )

    application.include_router(identity_router)
    application.include_router(cases_router)
    application.include_router(ingestion_router)
    application.include_router(rules_router)
    application.include_router(allocation_router)
    application.include_router(ptp_router)

    @application.get("/api/v1/health/live", response_model=Health)
    def live() -> Health:
        return Health()

    @application.get(
        "/api/v1/health/ready",
        response_model=Health,
        responses={503: problem_response("Dependency unavailable")},
    )
    def ready(request: Request) -> Health | JSONResponse:
        try:
            if request.app.state.readiness_check():
                return Health()
        except SQLAlchemyError:
            pass
        return problem(
            503,
            "NOT_READY",
            "Not ready",
            "A required dependency is unavailable.",
            request.state.trace_id,
        )

    return application


app = create_app()
