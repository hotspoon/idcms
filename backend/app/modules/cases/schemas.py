from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class CaseSummary(BaseModel):
    id: UUID
    customer_ref: str
    account_ref: str
    team: str
    status: Literal["OPEN", "CURED"]
    report_date: date
    dpd: int
    overdue_amount: Decimal
    outstanding_amount: Decimal
    currency: Literal["AED"]
    preferred_language: str
    assigned: bool
    version: int


class CasePage(BaseModel):
    items: list[CaseSummary]
    next_cursor: UUID | None


class HistoricalAccount(BaseModel):
    valid_from: datetime
    valid_to: datetime | None
    team: str
    status: str
    product_code: str
    currency: Literal["AED"]


class HistoricalCustomer(BaseModel):
    valid_from: datetime
    valid_to: datetime | None
    preferred_language: str


class HistoricalSnapshot(BaseModel):
    report_date: date
    source_revision: int
    received_at: datetime
    dpd: int
    overdue_amount: Decimal
    outstanding_amount: Decimal


class CaseHistory(BaseModel):
    case_id: UUID
    as_of: datetime
    account: HistoricalAccount | None
    customer: HistoricalCustomer | None
    snapshot: HistoricalSnapshot | None
