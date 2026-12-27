from datetime import date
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
