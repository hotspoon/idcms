from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PtpCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount_aed: Decimal = Field(gt=0, max_digits=19, decimal_places=2)
    due_date: date


class PaymentMatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payment_id: UUID
    amount_aed: Decimal = Field(gt=0, max_digits=19, decimal_places=2)


class PtpResponse(BaseModel):
    id: UUID
    case_id: UUID
    collector_id: UUID
    amount_aed: str
    due_date: date
    status: str


class SettlementRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: UUID
    amount_aed: Decimal = Field(gt=0, max_digits=19, decimal_places=2)


class DecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approve: bool


class SettlementResponse(BaseModel):
    id: UUID
    case_id: UUID
    requested_by: UUID
    decided_by: UUID | None
    amount_aed: str
    status: str
