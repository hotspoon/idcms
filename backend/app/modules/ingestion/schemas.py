from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

FixtureName = Literal["afs-golden", "payment-golden", "payment-rejected"]


class FixtureRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fixture: FixtureName


class ReplayRequest(FixtureRunRequest):
    reason: str = Field(min_length=8, max_length=256)


class FeedSummary(BaseModel):
    feed_code: str
    source_system: str
    last_sequence_no: int
    last_run_id: UUID | None
    updated_at: datetime | None


class JobRunSummary(BaseModel):
    id: UUID
    feed_code: str
    source_system: str
    business_date: date
    sequence_no: int
    state: str
    started_at: datetime
    ended_at: datetime | None
    expected_count: int | None
    observed_count: int | None
    rejected_count: int | None


class JobRunDetail(JobRunSummary):
    fingerprint: str
    parent_run_id: UUID | None
    expected_total: str | None
    observed_total: str | None
    errors: list[str]


class RejectItem(BaseModel):
    ordinal: int
    code: str


class RejectPage(BaseModel):
    items: list[RejectItem]
    total: int = Field(ge=0)


class AlertItem(BaseModel):
    id: UUID
    run_id: UUID
    severity: str
    code: str
    message: str
    created_at: datetime
    acknowledged_at: datetime | None
