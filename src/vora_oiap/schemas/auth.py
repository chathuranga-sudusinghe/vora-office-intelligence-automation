"""Safe HTTP request and response schemas for authentication."""

from __future__ import annotations

from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from vora_oiap.domain.identity import AccountStatus, PermissionKey, Principal, RoleKey


class LoginRequest(BaseModel):
    """Tenant-scoped local login credentials."""

    model_config = ConfigDict(extra="forbid")

    tenant_id: UUID
    email: str = Field(min_length=3, max_length=320)
    password: SecretStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not normalized:
            raise ValueError("email must not be blank")
        return normalized

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value():
            raise ValueError("password must not be empty")
        return value


class ChangePasswordRequest(BaseModel):
    """Current and replacement local credentials."""

    model_config = ConfigDict(extra="forbid")

    current_password: SecretStr
    new_password: SecretStr

    @field_validator("current_password", "new_password")
    @classmethod
    def validate_password(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value():
            raise ValueError("password must not be empty")
        return value


class CurrentUserResponse(BaseModel):
    """Browser-safe identity and explicit authorization state."""

    user_id: UUID
    tenant_id: UUID
    tenant_key: str
    department_id: UUID | None
    normalized_email: str
    display_name: str
    account_status: AccountStatus
    roles: tuple[RoleKey, ...]
    permissions: tuple[PermissionKey, ...]
    must_change_password: bool

    @classmethod
    def from_principal(cls, principal: Principal) -> Self:
        return cls(
            user_id=principal.user_id,
            tenant_id=principal.tenant_id,
            tenant_key=principal.tenant_key,
            department_id=principal.department_id,
            normalized_email=principal.identity.normalized_email,
            display_name=principal.identity.display_name,
            account_status=principal.status,
            roles=tuple(sorted(principal.role_keys, key=str)),
            permissions=tuple(sorted(principal.permission_keys, key=str)),
            must_change_password=principal.must_change_password,
        )
