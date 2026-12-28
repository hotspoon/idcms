"""Read-only local preflight for explicitly selected synthetic manifest/CSV pairs."""

import argparse
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.core.config import PROJECT_ROOT, Settings
from app.core.db import build_engine
from app.modules.identity.models import AppUser, RoleCode
from app.modules.identity.repository import IdentityRepository
from app.modules.ingestion.files import FeedInputError, read_manifest
from app.modules.ingestion.models import JobRun, ReconResult
from app.modules.ingestion.preflight import preflight
from app.modules.ingestion.runner import execute_fixture


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--csv", type=Path)
    parser.add_argument(
        "--run-fixture", choices=("afs-golden", "payment-golden", "payment-rejected")
    )
    parser.add_argument("--actor-username", default="data-operator")
    args = parser.parse_args()
    if args.run_fixture:
        return run_fixture(args.run_fixture, args.actor_username)
    if args.manifest is None or args.csv is None:
        parser.error("Provide --manifest and --csv, or use --run-fixture")
    try:
        with args.manifest.open("rb") as source:
            manifest = read_manifest(source)
        with args.csv.open("rb") as source:
            result = preflight(manifest, source, actual_name=args.csv.name)
    except (FeedInputError, OSError) as error:
        code = str(error) if isinstance(error, FeedInputError) else "INPUT_UNAVAILABLE"
        print(json.dumps({"status": "PREFLIGHT_FAILED", "error": code}))
        return 1
    print(
        json.dumps(
            {
                "status": "PREFLIGHT_PASSED" if result.controls_pass else "PREFLIGHT_FAILED",
                "published": False,
                **asdict(result),
            },
            default=str,
            indent=2,
        )
    )
    return 0 if result.controls_pass else 1


def run_fixture(name: str, actor_username: str) -> int:
    settings = Settings()
    fixture_dir = PROJECT_ROOT / "contracts" / "feeds" / "fixtures"
    manifest_path = fixture_dir / f"{name}.json"
    csv_path = fixture_dir / f"{name}.csv"
    now = datetime.now(UTC).replace(tzinfo=None)
    try:
        with manifest_path.open("rb") as manifest_source:
            manifest = read_manifest(manifest_source)
        engine = build_engine(settings)
        try:
            with sessionmaker(engine).begin() as session, csv_path.open("rb") as csv_source:
                user = session.scalar(select(AppUser).where(AppUser.username == actor_username))
                actor = IdentityRepository(session).active_actor(user.id) if user else None
                if actor is None or RoleCode.DATA_OPERATOR not in actor.roles:
                    print(json.dumps({"status": "RUN_FAILED", "error": "DATA_OPERATOR_REQUIRED"}))
                    return 1
                run_id = execute_fixture(
                    session,
                    actor.id,
                    now,
                    manifest,
                    csv_source,
                    actual_name=manifest.file_name,
                )
                run = session.get(JobRun, run_id)
                recon = session.get(ReconResult, run_id)
                assert run is not None
                print(
                    json.dumps(
                        {
                            "status": "RUN_COMPLETED",
                            "run_id": str(run.id),
                            "feed_code": run.feed_code,
                            "state": run.state,
                            "observed_count": recon.observed_count if recon else None,
                            "rejected_count": recon.rejected_count if recon else None,
                        },
                        indent=2,
                    )
                )
                return 0
        finally:
            engine.dispose()
    except (FeedInputError, OSError) as error:
        print(json.dumps({"status": "RUN_FAILED", "error": str(error)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
