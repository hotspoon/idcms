import csv
import hashlib
import io
import json
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.modules.ingestion.contracts import (
    AfsRow,
    CustomerRow,
    FeedCode,
    FileManifest,
    IlrepRow,
    PaymentRow,
)
from app.modules.ingestion.files import FeedInputError, read_file, read_manifest

EXAMPLES = json.loads(
    (Path(__file__).resolve().parents[2] / "contracts" / "feed-examples.json").read_text()
)


def make_csv(rows, model=PaymentRow):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(model.model_fields))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode()


def manifest_for(content, **changes):
    data = EXAMPLES["manifest_template"] | {
        "content_sha256": hashlib.sha256(content).hexdigest(),
        **changes,
    }
    return read_manifest(io.BytesIO(json.dumps(data).encode()))


def parse(content, manifest):
    return list(read_file(manifest, io.BytesIO(content), actual_name=manifest.file_name))


def test_contract_examples_and_csv_templates():
    for key, model in [
        ("icbs_customer", CustomerRow),
        ("afs_accounts", AfsRow),
        ("icbs_ilrep", IlrepRow),
        ("payment_postings", PaymentRow),
    ]:
        for row in EXAMPLES[key]:
            assert model.model_validate(row)
    rows = EXAMPLES["payment_postings"]
    content = make_csv(rows)
    result = parse(content, manifest_for(content, expected_row_count=3))
    assert [r.ordinal for r in result] == [1, 2, 3]
    assert [r.signed_amount for r in result] == [
        Decimal("400.00"),
        Decimal("600.00"),
        Decimal("-100.00"),
    ]
    assert all(r.row is not None and r.error_code is None for r in result)

    content = make_csv(EXAMPLES["afs_accounts"], AfsRow)
    result = parse(
        content,
        manifest_for(
            content,
            feed_code="AFS_ACCOUNTS",
            expected_signed_amount_aed=None,
            complete_through_utc=None,
        ),
    )
    assert result[0].row.source_revision == 1
    assert result[0].signed_amount is None


@pytest.mark.parametrize(
    "amount", [1.00, "1", "1.001", "NaN", "Infinity", "1e2", " 1.00", "100000000000000000.00"]
)
def test_money_is_exact_decimal_string(amount):
    with pytest.raises(ValidationError):
        PaymentRow.model_validate(EXAMPLES["payment_postings"][0] | {"amount_signed_aed": amount})


@pytest.mark.parametrize(
    "changes",
    [
        {"schema_version": 2},
        {"schema_version": True},
        {"expected_row_count": "1"},
        {"sequence_no": 0},
        {"file_name": "../data.csv"},
        {"file_name": "folder/data.csv"},
        {"complete_through_utc": None},
        {"expected_signed_amount_aed": None},
        {"produced_at_utc": "2027-01-05T20:05:00"},
        {"complete_through_utc": "2027-01-06T00:00:00Z"},
        {"unexpected": True},
        {"content_sha256": "not-a-hash"},
    ],
)
def test_bad_manifest_controls(changes):
    with pytest.raises(FeedInputError, match="MANIFEST_INVALID"):
        manifest_for(b"", **changes)


def test_duplicate_json_field_is_not_silently_accepted():
    with pytest.raises(FeedInputError, match="MANIFEST_DUPLICATE_FIELD"):
        read_manifest(io.BytesIO(b'{"schema_version": 1, "schema_version": 2}'))


def test_bad_row_keeps_amount_when_parseable_without_exposing_payload():
    row = EXAMPLES["payment_postings"][0]
    content = make_csv(
        [
            row | {"external_account_id": "=UNSAFE", "amount_signed_aed": "123.00"},
            row | {"amount_signed_aed": "unknown"},
            row | {"event_type": "REVERSAL", "amount_signed_aed": "-10.00"},
        ]
    )
    result = parse(content, manifest_for(content))
    assert [r.error_code for r in result] == ["ROW_INVALID"] * 3
    assert [r.signed_amount for r in result] == [Decimal("123.00"), None, Decimal("-10.00")]
    assert all(r.row is None for r in result)


@pytest.mark.parametrize(
    "content, code",
    [
        (b"wrong,header\r\n", "HEADER_MISMATCH"),
        (b"\xff", "CSV_INVALID"),
        ((",".join(PaymentRow.model_fields) + '\n"bad').encode(), "CSV_INVALID"),
    ],
)
def test_invalid_csv_file(content, code):
    with pytest.raises(FeedInputError, match=code):
        parse(content, manifest_for(content))


def test_file_hash_filename_and_size(monkeypatch):
    content = make_csv(EXAMPLES["payment_postings"])
    manifest = manifest_for(content)
    with pytest.raises(FeedInputError, match="HASH_MISMATCH"):
        parse(content + b"extra", manifest)
    with pytest.raises(FeedInputError, match="FILENAME_MISMATCH"):
        list(read_file(manifest, io.BytesIO(content), actual_name="wrong.csv"))
    monkeypatch.setattr("app.modules.ingestion.files.MAX_FILE_BYTES", 10)
    with pytest.raises(FeedInputError, match="FILE_TOO_LARGE"):
        parse(content, manifest)


@pytest.mark.parametrize(
    "changes",
    [
        {"oldest_unpaid_due_date": None},
        {"oldest_unpaid_due_date": "2027-01-05"},
        {"overdue_amount_aed": "12000.01"},
        {"report_date": "20270104"},
        {"currency": "USD"},
    ],
)
def test_ilrep_invariants(changes):
    with pytest.raises(ValidationError):
        IlrepRow.model_validate(EXAMPLES["icbs_ilrep"][0] | changes)


def test_afs_manifest_rejects_payment_controls():
    with pytest.raises(FeedInputError):
        manifest_for(b"", feed_code=FeedCode.AFS)


def test_generated_contract_schemas_are_current():
    for model in (FileManifest, CustomerRow, AfsRow, IlrepRow, PaymentRow):
        location = (
            Path(__file__).resolve().parents[2] / "contracts" / "feeds" / f"{model.__name__}.json"
        )
        assert json.loads(location.read_text()) == model.model_json_schema()


def test_preflight_counts_duplicates_in_control_not_as_new_publication():
    from app.modules.ingestion.preflight import preflight

    first, second, reversal = EXAMPLES["payment_postings"]
    content = make_csv([first, second, first, reversal])
    manifest = manifest_for(content, expected_row_count=4, expected_signed_amount_aed="1300.00")
    result = preflight(manifest, io.BytesIO(content), actual_name=manifest.file_name)
    assert result.controls_pass
    assert result.valid_count == 4  # duplicate detection happens after preflight
    assert result.observed_total == Decimal("1300.00")


def test_preflight_block_mismatch_and_invalid_rows():
    from app.modules.ingestion.preflight import preflight

    row = EXAMPLES["payment_postings"][0]
    content = make_csv([row | {"currency": "USD"}])
    manifest = manifest_for(content, expected_row_count=2, expected_signed_amount_aed="1.00")
    result = preflight(manifest, io.BytesIO(content), actual_name=manifest.file_name)
    assert not result.controls_pass
    assert result.rejected_count == 1
    assert result.observed_total == Decimal("400.00")
    assert set(result.errors) == {"COUNT_MISMATCH", "AMOUNT_MISMATCH", "INVALID_ROWS"}


def test_preflight_unknown_amount_is_not_zero():
    from app.modules.ingestion.preflight import preflight

    content = make_csv([EXAMPLES["payment_postings"][0] | {"amount_signed_aed": "?"}])
    manifest = manifest_for(content)
    result = preflight(manifest, io.BytesIO(content), actual_name=manifest.file_name)
    assert not result.controls_pass
    assert result.observed_total is None
    assert result.unknown_amount_count == 1


def test_preflight_incomplete_stream_never_passes():
    from app.modules.ingestion.preflight import preflight

    content = make_csv([EXAMPLES["payment_postings"][0]]) + b'"broken'
    manifest = manifest_for(content, expected_signed_amount_aed="400.00")
    result = preflight(manifest, io.BytesIO(content), actual_name=manifest.file_name)
    assert not result.controls_pass and not result.scan_complete
    assert result.observed_count == 1
    assert result.observed_total is None
    assert "CSV_INVALID" in result.errors
