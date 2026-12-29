from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AllocationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    collector_ids: list[UUID] = Field(min_length=1, max_length=100)


class AllocationResponse(BaseModel):
    id: UUID
    case_id: UUID
    collector_id: UUID
    assigned_at: str
    reason: str
