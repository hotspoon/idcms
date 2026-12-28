"""Read-only local preflight for explicitly selected synthetic manifest/CSV pairs."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from app.modules.ingestion.files import FeedInputError, read_manifest
from app.modules.ingestion.preflight import preflight


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--csv", type=Path, required=True)
    args = parser.parse_args()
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


if __name__ == "__main__":
    raise SystemExit(main())
