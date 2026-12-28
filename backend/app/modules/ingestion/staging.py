"""Persist a file preflight and candidate rows in one caller-owned transaction."""

import json
from dataclasses import asdict, replace
from hashlib import sha256
from typing import BinaryIO
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.cases.changes import ChangeContext, record_change
from app.modules.ingestion.contracts import FileManifest
from app.modules.ingestion.files import FeedInputError, FileRow
from app.modules.ingestion.models import JobRun, ReconResult, RejectRecord, StagingRow
from app.modules.ingestion.preflight import preflight

UNVERIFIED_INPUT = {"FILE_TOO_LARGE", "FILENAME_MISMATCH", "HASH_MISMATCH"}


def canonical_json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def stage_file(
    session: Session,
    ctx: ChangeContext,
    manifest: FileManifest,
    source: BinaryIO,
    *,
    actual_name: str,
    reviewed_replay: bool = False,
) -> UUID:
    """Stage only, never publish. A failed call requires transaction rollback."""
    manifest_json = canonical_json(manifest.model_dump(mode="json"))
    key = sha256(manifest_json.encode()).hexdigest()
    existing = session.scalar(select(JobRun).where(JobRun.run_key == key))
    if existing is not None:
        # A claimed hash alone never proves this input is the prior file.
        result = preflight(manifest, source, actual_name=actual_name)
        if invalid := UNVERIFIED_INPUT.intersection(result.errors):
            raise FeedInputError(sorted(invalid)[0])
        return existing.id

    parent_id = UUID(manifest.supersedes_run_id) if manifest.supersedes_run_id else None
    if parent_id is not None:
        if not reviewed_replay:
            raise FeedInputError("REPLAY_NOT_REVIEWED")
        parent = session.get(JobRun, parent_id)
        if (
            parent is None
            or parent.state != "NEEDS_REVIEW"
            or (parent.feed_code, parent.source_system, parent.business_date, parent.sequence_no)
            != (
                manifest.feed_code,
                manifest.source_system,
                manifest.business_date,
                manifest.sequence_no,
            )
        ):
            raise FeedInputError("INVALID_REPLAY_PARENT")
    window = select(JobRun.id).where(
        JobRun.feed_code == manifest.feed_code,
        JobRun.source_system == manifest.source_system,
        JobRun.sequence_no == manifest.sequence_no,
    )
    if session.scalar(window.where(JobRun.state == "RECONCILING").limit(1)) is not None:
        raise FeedInputError("WINDOW_PENDING")
    if parent_id is None and session.scalar(window.limit(1)) is not None:
        raise FeedInputError("REPLAY_PARENT_REQUIRED")
    run_id = uuid4()
    session.add(
        JobRun(
            id=run_id,
            run_key=key,
            feed_code=manifest.feed_code,
            source_system=manifest.source_system,
            business_date=manifest.business_date,
            sequence_no=manifest.sequence_no,
            fingerprint=manifest.content_sha256,
            manifest_json=manifest_json,
            parent_run_id=parent_id,
            state="VALIDATING",
            started_at=ctx.now,
        )
    )
    session.flush()
    run = session.get(JobRun, run_id)
    assert run is not None
    staged: list[dict] = []
    rejected: list[dict] = []

    def flush_rows() -> None:
        if staged:
            session.execute(StagingRow.__table__.insert(), staged)
            staged.clear()
        if rejected:
            session.execute(RejectRecord.__table__.insert(), rejected)
            rejected.clear()

    def on_row(item: FileRow) -> None:
        base = {"id": uuid4(), "run_id": run_id, "ordinal": item.ordinal}
        if item.row is not None:
            payload = canonical_json(item.row.model_dump(mode="json"))
            staged.append(
                base
                | {
                    "canonical_payload_json": payload,
                    "payload_hash": sha256(payload.encode()).hexdigest(),
                }
            )
        else:
            rejected.append(base | {"code": item.error_code})
        if len(staged) + len(rejected) >= 250:
            flush_rows()

    result = preflight(manifest, source, actual_name=actual_name, on_row=on_row)
    if invalid := UNVERIFIED_INPUT.intersection(result.errors):
        # No durable run is created for bytes that failed integrity verification.
        raise FeedInputError(sorted(invalid)[0])
    flush_rows()
    fields = asdict(result)
    errors = fields.pop("errors")
    session.add(ReconResult(run_id=run_id, errors_json=canonical_json(errors), **fields))
    run.state = "RECONCILING" if result.controls_pass else "NEEDS_REVIEW"
    run.ended_at = None if result.controls_pass else ctx.now
    run.row_version += 1
    record_change(
        session,
        replace(ctx, run_id=run_id),
        "FILE_STAGED" if result.controls_pass else "FILE_PREFLIGHT_REJECTED",
        "JOB_RUN",
        run_id,
        None,
        {
            "state": run.state,
            "parent_run_id": parent_id,
            "observed_count": result.observed_count,
            "review_reason": "SOURCE_CORRECTION_REVIEWED" if parent_id else None,
        },
    )
    session.flush()
    return run_id
