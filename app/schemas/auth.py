from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field, SecretStr


def normalize_username(value: object) -> object:
    if isinstance(value, str):
        return value.strip().lower()
    return value


Username = Annotated[
    str,
    Field(min_length=1, max_length=64, pattern=r"^[^\x00]+$"),
    BeforeValidator(normalize_username),
]
Role = Literal["user", "admin"]


class Registration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr | None = None
    username: Username
    password: Annotated[SecretStr, Field(min_length=8, max_length=128)]


class RoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Role


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    username: str
    role: Role
    is_active: bool
    created_at: datetime


class RefreshRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    refresh_token: SecretStr


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
