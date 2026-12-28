"""Version-one synthetic source contracts; no database writes or source I/O."""

import re
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_MANIFEST_BYTES = 16 * 1024


MONEY_PATTERN = r"-?(?:0|[1-9][0-9]{0,16})\.[0-9]{2}"
CONTROL_MONEY_PATTERN = r"-?(?:0|[1-9][0-9]{0,35})\.[0-9]{2}"
DATE_PATTERN = r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
UTC_PATTERN = DATE_PATTERN + r"T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|\+00:00)"


def parse_money(value: object) -> Decimal:
    # Reject JSON numbers, exponents, whitespace, rounding and non-finite values.
    if not isinstance(value, str) or not re.fullmatch(MONEY_PATTERN, value):
        raise ValueError("Expected a canonical AED decimal string")
    return Decimal(value)


def parse_control_money(value: object) -> Decimal:
    if not isinstance(value, str) or not re.fullmatch(CONTROL_MONEY_PATTERN, value):
        raise ValueError("Expected a canonical AED control total")
    return Decimal(value)


def parse_nonnegative_money(value: object) -> Decimal:
    result = parse_money(value)
    if result.is_signed():
        raise ValueError("Expected a nonnegative amount")
    return result


def parse_date(value: object) -> date:
    if not isinstance(value, str) or not re.fullmatch(DATE_PATTERN, value):
        raise ValueError("Expected an ISO calendar date")
    return date.fromisoformat(value)


def parse_utc(value: object) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(UTC_PATTERN, value):
        raise ValueError("Expected an ISO UTC timestamp")
    return datetime.fromisoformat(value)


ControlMoneyText = Annotated[str, StringConstraints(pattern=f"^{CONTROL_MONEY_PATTERN}$")]
ControlMoney = Annotated[
    Decimal, BeforeValidator(parse_control_money, json_schema_input_type=ControlMoneyText)
]
MoneyText = Annotated[str, StringConstraints(pattern=f"^{MONEY_PATTERN}$")]
NonnegativeMoneyText = Annotated[str, StringConstraints(pattern=f"^{MONEY_PATTERN[2:]}$")]
DateText = Annotated[str, StringConstraints(pattern=f"^{DATE_PATTERN}$")]
UtcText = Annotated[str, StringConstraints(pattern=f"^{UTC_PATTERN}$")]
Money = Annotated[Decimal, BeforeValidator(parse_money, json_schema_input_type=MoneyText)]
NonnegativeMoney = Annotated[
    Decimal, BeforeValidator(parse_nonnegative_money, json_schema_input_type=NonnegativeMoneyText)
]
SourceDate = Annotated[date, BeforeValidator(parse_date, json_schema_input_type=DateText)]
UtcInstant = Annotated[AwareDatetime, BeforeValidator(parse_utc, json_schema_input_type=UtcText)]
ExternalKey = Annotated[
    str, StringConstraints(min_length=1, max_length=64, pattern=r"^[A-Z0-9][A-Z0-9_-]*$")
]
Code = Annotated[
    str, StringConstraints(min_length=1, max_length=32, pattern=r"^[A-Z0-9][A-Z0-9_-]*$")
]
Revision = Annotated[int, Field(strict=True, ge=1, le=2147483647)]


class FeedCode(StrEnum):
    CUSTOMER = "ICBS_CUSTOMER"
    AFS = "AFS_ACCOUNTS"
    ILREP = "ICBS_ILREP"
    PAYMENTS = "PAYMENT_POSTINGS"


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=False)


class FileManifest(Contract):
    schema_version: Literal[1]
    feed_code: Literal[FeedCode.AFS, FeedCode.PAYMENTS]
    business_date: SourceDate
    source_system: Code
    sequence_no: Revision
    file_name: Annotated[
        str, StringConstraints(max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*\.csv$")
    ]
    content_sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    expected_row_count: Annotated[int, Field(strict=True, ge=0, le=MAX_FILE_BYTES)]
    expected_signed_amount_aed: ControlMoney | None
    complete_through_utc: UtcInstant | None
    produced_at_utc: UtcInstant
    supersedes_run_id: (
        Annotated[
            str,
            StringConstraints(
                pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
            ),
        ]
        | None
    ) = None

    @field_validator("schema_version", mode="before")
    @classmethod
    def strict_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("Expected an integer schema version")
        return value

    @model_validator(mode="after")
    def check_controls(self) -> "FileManifest":
        if self.feed_code == FeedCode.PAYMENTS:
            if self.expected_signed_amount_aed is None or self.complete_through_utc is None:
                raise ValueError("Payment total and completeness must be provided")
            if self.complete_through_utc > self.produced_at_utc:
                raise ValueError("Completeness cannot exceed production time")
        elif self.expected_signed_amount_aed is not None or self.complete_through_utc is not None:
            raise ValueError("AFS uses count controls only")
        return self


class CustomerRow(Contract):
    external_customer_id: ExternalKey
    source_revision: Revision
    display_name: Annotated[
        str,
        StringConstraints(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9 .'-]*$"),
    ]
    preferred_language: Annotated[str, StringConstraints(pattern=r"^[a-z]{2,3}$")]
    updated_at_utc: UtcInstant


class AfsRow(Contract):
    external_account_id: ExternalKey
    external_customer_id: ExternalKey
    source_revision: Revision
    team_code: Code
    product_code: Code
    currency: Literal["AED"]


class IlrepRow(Contract):
    external_account_id: ExternalKey
    report_date: SourceDate
    source_revision: Revision
    oldest_unpaid_due_date: SourceDate | None
    overdue_amount_aed: NonnegativeMoney
    outstanding_amount_aed: NonnegativeMoney
    currency: Literal["AED"]
    updated_at_utc: UtcInstant

    @model_validator(mode="after")
    def check_balance(self) -> "IlrepRow":
        if self.overdue_amount_aed > self.outstanding_amount_aed:
            raise ValueError("Overdue exceeds outstanding")
        if self.overdue_amount_aed > 0 and (
            self.oldest_unpaid_due_date is None or self.oldest_unpaid_due_date > self.report_date
        ):
            raise ValueError("Positive overdue requires a valid due date")
        return self


class PaymentRow(Contract):
    external_payment_id: ExternalKey
    external_account_id: ExternalKey
    event_type: Literal["POST", "REVERSAL"]
    effective_at_utc: UtcInstant
    amount_signed_aed: Money
    currency: Literal["AED"]
    reverses_external_payment_id: ExternalKey | None

    @model_validator(mode="after")
    def check_sign(self) -> "PaymentRow":
        if self.event_type == "POST":
            if self.amount_signed_aed <= 0 or self.reverses_external_payment_id is not None:
                raise ValueError("Posting requires positive amount and no reversal reference")
        elif (
            self.amount_signed_aed >= 0
            or self.reverses_external_payment_id is None
            or self.reverses_external_payment_id == self.external_payment_id
        ):
            raise ValueError("Reversal requires negative amount and a distinct reference")
        return self
