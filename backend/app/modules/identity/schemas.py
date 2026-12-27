from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.modules.identity.models import RoleCode


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=64)
    password: SecretStr = Field(min_length=1, max_length=128)


class AccessResponse(BaseModel):
    access_token: str
    expires_in: int
    token_type: str = "bearer"


class Actor(BaseModel):
    id: UUID
    username: str
    roles: list[RoleCode]
    team_ids: list[UUID]
