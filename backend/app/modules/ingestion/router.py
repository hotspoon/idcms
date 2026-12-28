import json
from hashlib import sha256
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from sqlalchemy import func, select

from app.core.config import PROJECT_ROOT
from app.core.errors import problem_response
from app.modules.cases.changes import ChangeConflict, ChangeContext
from app.modules.identity.models import RoleCode
from app.modules.identity.repository import IdentityRepository
from app.modules.identity.router import Credentials, access_token, service, unauthorized
from app.modules.identity.service import digest
from app.modules.ingestion.files import FeedInputError, read_manifest
from app.modules.ingestion.models import (
    FeedCheckpoint,
    JobRun,
    OperationKey,
    ReconResult,
    RejectRecord,
)
from app.modules.ingestion.publication import acquire_lease, publish_run
from app.modules.ingestion.schemas import (
    AlertItem,
    FeedSummary,
    FixtureRunRequest,
    JobRunDetail,
    JobRunSummary,
    RejectItem,
    RejectPage,
    ReplayRequest,
)
from app.modules.ingestion.staging import stage_file

router = APIRouter(
    prefix="/api/v1",
    responses={
        401: problem_response("Authentication required"),
        403: problem_response("Forbidden"),
        404: problem_response("Not found"),
        409: problem_response("Conflict"),
        422: problem_response("Invalid request"),
    },
)

READ_ROLES = {RoleCode.DATA_OPERATOR, RoleCode.AUDITOR}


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


def require_read_operator(request: Request, credentials: Credentials):
    actor = actor_for(request, credentials)
    if not READ_ROLES.intersection(actor.roles):
        raise HTTPException(status_code=403)
    return actor


def run_summary(run: JobRun, recon: ReconResult | None) -> JobRunSummary:
    return JobRunSummary(
        id=run.id,
        feed_code=run.feed_code,
        source_system=run.source_system,
        business_date=run.business_date,
        sequence_no=run.sequence_no,
        state=run.state,
        started_at=run.started_at,
        ended_at=run.ended_at,
        expected_count=recon.expected_count if recon else None,
        observed_count=recon.observed_count if recon else None,
        rejected_count=recon.rejected_count if recon else None,
    )


def claim_operation(
    session,
    actor_id: UUID,
    operation: str,
    key: str,
    request_hash: str,
    now,
) -> OperationKey:
    existing = session.execute(
        select(OperationKey)
        .where(
            OperationKey.actor_id == actor_id,
            OperationKey.operation == operation,
            OperationKey.key == key,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if existing is not None:
        if existing.request_hash != request_hash:
            raise ChangeConflict("Idempotency key was reused with a different request")
        return existing
    record = OperationKey(
        id=uuid4(),
        actor_id=actor_id,
        operation=operation,
        key=key,
        request_hash=request_hash,
        created_at=now,
    )
    session.add(record)
    session.flush()
    return record


def add_review_alert(session, run: JobRun, now) -> None:
    from app.modules.ingestion.models import OperationalAlert

    session.add(
        OperationalAlert(
            id=uuid4(),
            run_id=run.id,
            severity="ERROR",
            code="RUN_NEEDS_REVIEW",
            message="Feed controls or row validation require operator review.",
            created_at=now,
        )
    )


@router.get("/feeds", response_model=list[FeedSummary])
def list_feeds(request: Request, credentials: Credentials) -> list[FeedSummary]:
    require_read_operator(request, credentials)
    auth = service(request)
    with auth.sessions() as session:
        checkpoints = session.scalars(
            select(FeedCheckpoint).order_by(FeedCheckpoint.feed_code)
        ).all()
        return [
            FeedSummary(
                feed_code=item.feed_code,
                source_system=item.source_system,
                last_sequence_no=item.sequence_no,
                last_run_id=item.run_id,
                updated_at=item.updated_at,
            )
            for item in checkpoints
        ]


@router.get("/job-runs", response_model=list[JobRunSummary])
def list_runs(
    request: Request,
    credentials: Credentials,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[JobRunSummary]:
    require_read_operator(request, credentials)
    auth = service(request)
    with auth.sessions() as session:
        runs = session.scalars(select(JobRun).order_by(JobRun.started_at.desc()).limit(limit)).all()
        recons = {
            item.run_id: item
            for item in session.scalars(
                select(ReconResult).where(ReconResult.run_id.in_([run.id for run in runs]))
            )
        }
        return [run_summary(run, recons.get(run.id)) for run in runs]


@router.get("/job-runs/{run_id}", response_model=JobRunDetail)
def get_run(run_id: UUID, request: Request, credentials: Credentials) -> JobRunDetail:
    require_read_operator(request, credentials)
    auth = service(request)
    with auth.sessions() as session:
        run = session.get(JobRun, run_id)
        if run is None:
            raise HTTPException(status_code=404)
        recon = session.get(ReconResult, run_id)
        summary = run_summary(run, recon)
        errors = json.loads(recon.errors_json) if recon else []
        return JobRunDetail(
            **summary.model_dump(),
            fingerprint=run.fingerprint,
            parent_run_id=run.parent_run_id,
            expected_total=str(recon.expected_total)
            if recon and recon.expected_total is not None
            else None,
            observed_total=str(recon.observed_total)
            if recon and recon.observed_total is not None
            else None,
            errors=errors,
        )


@router.get("/job-runs/{run_id}/rejects", response_model=RejectPage)
def list_rejects(
    run_id: UUID,
    request: Request,
    credentials: Credentials,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> RejectPage:
    require_read_operator(request, credentials)
    auth = service(request)
    with auth.sessions() as session:
        if session.get(JobRun, run_id) is None:
            raise HTTPException(status_code=404)
        query = (
            select(RejectRecord).where(RejectRecord.run_id == run_id).order_by(RejectRecord.ordinal)
        )
        rows = session.scalars(query.limit(limit)).all()
        total = (
            session.scalar(
                select(func.count()).select_from(RejectRecord).where(RejectRecord.run_id == run_id)
            )
            or 0
        )
        return RejectPage(
            items=[RejectItem(ordinal=row.ordinal, code=row.code) for row in rows], total=total
        )


@router.get("/alerts", response_model=list[AlertItem])
def list_alerts(request: Request, credentials: Credentials) -> list[AlertItem]:
    require_read_operator(request, credentials)
    from app.modules.ingestion.models import OperationalAlert

    auth = service(request)
    with auth.sessions() as session:
        alerts = session.scalars(
            select(OperationalAlert).order_by(OperationalAlert.created_at.desc()).limit(100)
        ).all()
        return [AlertItem.model_validate(alert, from_attributes=True) for alert in alerts]


@router.post("/feeds/{feed_code}/runs", response_model=JobRunDetail, status_code=202)
def run_fixture(
    feed_code: str,
    payload: FixtureRunRequest,
    request: Request,
    response: Response,
    credentials: Credentials,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> JobRunDetail:
    actor = actor_for(request, credentials)
    if RoleCode.DATA_OPERATOR not in actor.roles:
        raise HTTPException(status_code=403)
    if not idempotency_key or len(idempotency_key) > 128:
        raise HTTPException(status_code=428, detail="Idempotency-Key required")
    fixture_dir = PROJECT_ROOT / "contracts" / "feeds" / "fixtures"
    manifest_path = fixture_dir / f"{payload.fixture}.json"
    csv_path = fixture_dir / f"{payload.fixture}.csv"
    if not manifest_path.is_file() or not csv_path.is_file():
        raise HTTPException(status_code=404)
    auth = service(request)
    now = auth.now()
    try:
        with manifest_path.open("rb") as source:
            manifest = read_manifest(source)
        if manifest.feed_code.value != feed_code:
            raise HTTPException(status_code=422, detail="Fixture feed mismatch")
        with auth.sessions.begin() as session, csv_path.open("rb") as csv_source:
            operation = claim_operation(
                session,
                actor.id,
                "RUN_FIXTURE",
                idempotency_key,
                sha256(f"{feed_code}|{payload.fixture}".encode()).hexdigest(),
                now,
            )
            ctx = ChangeContext(now, actor.id, request.state.trace_id)
            run_id = stage_file(
                session,
                ctx,
                manifest,
                csv_source,
                actual_name=manifest.file_name,
            )
            operation.run_id = run_id
            run = session.get(JobRun, run_id)
            assert run is not None
            if run.state == "NEEDS_REVIEW":
                add_review_alert(session, run, now)
            if run.state == "RECONCILING":
                token = acquire_lease(session, run.feed_code, run.source_system, actor.id, now)
                publish_run(session, ctx, run_id, token)
            run = session.get(JobRun, run_id)
            recon = session.get(ReconResult, run_id)
            assert run is not None
            summary = run_summary(run, recon)
            errors = json.loads(recon.errors_json) if recon else []
            response.headers["Location"] = f"/api/v1/job-runs/{run.id}"
            return JobRunDetail(
                **summary.model_dump(),
                fingerprint=run.fingerprint,
                parent_run_id=run.parent_run_id,
                expected_total=str(recon.expected_total)
                if recon and recon.expected_total is not None
                else None,
                observed_total=str(recon.observed_total)
                if recon and recon.observed_total is not None
                else None,
                errors=errors,
            )
    except FeedInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except ChangeConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/job-runs/{run_id}/replay", response_model=JobRunDetail, status_code=202)
def replay_run(
    run_id: UUID,
    payload: ReplayRequest,
    request: Request,
    response: Response,
    credentials: Credentials,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> JobRunDetail:
    actor = actor_for(request, credentials)
    if RoleCode.DATA_OPERATOR not in actor.roles:
        raise HTTPException(status_code=403)
    if not idempotency_key or len(idempotency_key) > 128:
        raise HTTPException(status_code=428, detail="Idempotency-Key required")
    fixture_dir = PROJECT_ROOT / "contracts" / "feeds" / "fixtures"
    manifest_path = fixture_dir / f"{payload.fixture}.json"
    csv_path = fixture_dir / f"{payload.fixture}.csv"
    if not manifest_path.is_file() or not csv_path.is_file():
        raise HTTPException(status_code=404)
    auth = service(request)
    now = auth.now()
    try:
        with manifest_path.open("rb") as manifest_source:
            source_manifest = read_manifest(manifest_source)
        with auth.sessions.begin() as session, csv_path.open("rb") as csv_source:
            operation = claim_operation(
                session,
                actor.id,
                "REPLAY_RUN",
                idempotency_key,
                sha256(f"{run_id}|{payload.fixture}|{payload.reason}".encode()).hexdigest(),
                now,
            )
            parent = session.get(JobRun, run_id)
            if parent is None:
                raise HTTPException(status_code=404)
            if parent.state != "NEEDS_REVIEW":
                raise HTTPException(
                    status_code=409, detail="Only NEEDS_REVIEW runs can be replayed"
                )
            if source_manifest.feed_code.value != parent.feed_code:
                raise HTTPException(status_code=422, detail="Replay fixture feed mismatch")
            manifest = type(source_manifest).model_validate(
                source_manifest.model_dump(mode="json") | {"supersedes_run_id": str(run_id)}
            )
            ctx = ChangeContext(now, actor.id, request.state.trace_id)
            new_run_id = stage_file(
                session,
                ctx,
                manifest,
                csv_source,
                actual_name=manifest.file_name,
                reviewed_replay=True,
            )
            operation.run_id = new_run_id
            run = session.get(JobRun, new_run_id)
            assert run is not None
            if run.state == "RECONCILING":
                token = acquire_lease(session, run.feed_code, run.source_system, actor.id, now)
                publish_run(session, ctx, new_run_id, token)
            run = session.get(JobRun, new_run_id)
            recon = session.get(ReconResult, new_run_id)
            assert run is not None
            summary = run_summary(run, recon)
            errors = json.loads(recon.errors_json) if recon else []
            response.headers["Location"] = f"/api/v1/job-runs/{run.id}"
            return JobRunDetail(
                **summary.model_dump(),
                fingerprint=run.fingerprint,
                parent_run_id=run.parent_run_id,
                expected_total=str(recon.expected_total)
                if recon and recon.expected_total is not None
                else None,
                observed_total=str(recon.observed_total)
                if recon and recon.observed_total is not None
                else None,
                errors=errors,
            )
    except FeedInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except ChangeConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
