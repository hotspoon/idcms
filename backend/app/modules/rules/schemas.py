from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RuleDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule_code: str = Field(min_length=1, max_length=64, pattern=r"^[A-Z][A-Z0-9_]*$")
    payload: dict[str, object]


class RuleDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_version: int = Field(ge=1)


class RuleActivateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    effective_from: datetime


class RuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    rule_code: str
    version_no: int
    state: str
    payload_hash: str
    effective_from: datetime | None
    effective_to: datetime | None
    row_version: int
