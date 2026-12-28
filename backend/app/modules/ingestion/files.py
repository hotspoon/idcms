"""Read a verified bounded CSV snapshot; never resolve paths supplied by a manifest."""

import csv
import hashlib
import io
import json
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from tempfile import SpooledTemporaryFile
from typing import BinaryIO

from pydantic import ValidationError

from app.modules.ingestion.contracts import (
    MAX_FILE_BYTES,
    MAX_MANIFEST_BYTES,
    AfsRow,
    FeedCode,
    FileManifest,
    PaymentRow,
    parse_money,
)


class FeedInputError(ValueError):
    """A safe error code for malformed or untrusted input."""


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise FeedInputError("MANIFEST_DUPLICATE_FIELD")
        result[key] = value
    return result


def read_manifest(source: BinaryIO) -> FileManifest:
    raw = source.read(MAX_MANIFEST_BYTES + 1)
    if len(raw) > MAX_MANIFEST_BYTES:
        raise FeedInputError("MANIFEST_TOO_LARGE")
    try:
        payload = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
        if not isinstance(payload, dict) or type(payload.get("schema_version")) is not int:
            raise FeedInputError("MANIFEST_INVALID")
        return FileManifest.model_validate(payload)
    except (UnicodeError, json.JSONDecodeError, ValidationError, RecursionError):
        raise FeedInputError("MANIFEST_INVALID") from None


@dataclass(frozen=True)
class FileRow:
    ordinal: int
    row: AfsRow | PaymentRow | None
    signed_amount: Decimal | None
    error_code: str | None


def read_file(manifest: FileManifest, source: BinaryIO, *, actual_name: str) -> Iterator[FileRow]:
    """Hash exactly the bytes parsed, using a disk-backed spool for larger files."""
    if actual_name != manifest.file_name:
        raise FeedInputError("FILENAME_MISMATCH")
    model = PaymentRow if manifest.feed_code == FeedCode.PAYMENTS else AfsRow
    fields = tuple(model.model_fields)
    digest = hashlib.sha256()
    size = 0
    with SpooledTemporaryFile(max_size=1024 * 1024, mode="w+b") as snapshot:
        while chunk := source.read(64 * 1024):
            size += len(chunk)
            if size > MAX_FILE_BYTES:
                raise FeedInputError("FILE_TOO_LARGE")
            digest.update(chunk)
            snapshot.write(chunk)
        if digest.hexdigest() != manifest.content_sha256:
            raise FeedInputError("HASH_MISMATCH")
        snapshot.seek(0)
        with io.TextIOWrapper(snapshot, encoding="utf-8", errors="strict", newline="") as text:
            reader = csv.reader(text, strict=True)
            try:
                header = next(reader, None)
                if header != list(fields):
                    raise FeedInputError("HEADER_MISMATCH")
                for ordinal, values in enumerate(reader, start=1):
                    if len(values) != len(fields):
                        yield FileRow(ordinal, None, None, "ROW_SHAPE")
                        continue
                    payload: dict[str, object] = dict(zip(fields, values, strict=True))
                    amount = None
                    if model is PaymentRow:
                        try:
                            amount = parse_money(payload["amount_signed_aed"])
                        except ValueError:
                            pass
                        if payload["reverses_external_payment_id"] == "":
                            payload["reverses_external_payment_id"] = None
                    else:
                        raw_revision = str(payload["source_revision"])
                        if (
                            raw_revision.isascii()
                            and raw_revision.isdecimal()
                            and len(raw_revision) <= 10
                        ):
                            payload["source_revision"] = int(raw_revision)
                    try:
                        row = model.model_validate(payload)
                    except ValidationError:
                        yield FileRow(ordinal, None, amount, "ROW_INVALID")
                    else:
                        yield FileRow(ordinal, row, amount, None)
            except (UnicodeError, csv.Error):
                raise FeedInputError("CSV_INVALID") from None
