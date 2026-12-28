"""Check source controls before staging. A good preflight is NOT a publish decision."""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal, localcontext
from typing import BinaryIO

from app.modules.ingestion.contracts import FeedCode, FileManifest
from app.modules.ingestion.files import FeedInputError, FileRow, read_file


@dataclass(frozen=True)
class PreflightResult:
    expected_count: int
    observed_count: int
    valid_count: int
    rejected_count: int
    expected_total: Decimal | None
    observed_total: Decimal | None
    unknown_amount_count: int
    scan_complete: bool
    errors: tuple[str, ...]

    @property
    def controls_pass(self) -> bool:
        return self.scan_complete and not self.errors


def preflight(
    manifest: FileManifest,
    source: BinaryIO,
    *,
    actual_name: str,
    on_row: Callable[[FileRow], None] | None = None,
) -> PreflightResult:
    """Use O(1) counting memory; all rows count in source controls, including repeats."""
    count = valid = rejects = unknown = 0
    signed_sum = Decimal("0.00")
    is_payment = manifest.feed_code == FeedCode.PAYMENTS
    errors: list[str] = []
    scan_complete = False
    with localcontext() as ctx:
        ctx.prec = 38  # exact sum even for the maximum-size input of DECIMAL(19,2) rows
        try:
            for item in read_file(manifest, source, actual_name=actual_name):
                if on_row is not None:
                    on_row(item)
                count += 1
                if item.error_code is not None:
                    rejects += 1
                else:
                    valid += 1
                if is_payment:
                    if item.signed_amount is None:
                        unknown += 1
                    else:
                        signed_sum += item.signed_amount
        except FeedInputError as error:
            errors.append(str(error))
        else:
            scan_complete = True
    if rejects:
        errors.append("INVALID_ROWS")
    if scan_complete and count != manifest.expected_row_count:
        errors.append("COUNT_MISMATCH")
    if is_payment and unknown:
        errors.append("UNKNOWN_AMOUNTS")
    observed_total = signed_sum if is_payment and scan_complete and unknown == 0 else None
    if is_payment and scan_complete and observed_total != manifest.expected_signed_amount_aed:
        errors.append("AMOUNT_MISMATCH")
    return PreflightResult(
        manifest.expected_row_count,
        count,
        valid,
        rejects,
        manifest.expected_signed_amount_aed,
        observed_total,
        unknown,
        scan_complete,
        tuple(errors),
    )
