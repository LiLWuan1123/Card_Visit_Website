import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.memberships.schemas import MemberOut

OffboardActionCode = Literal[
    "QR_REVOKE",
    "QR_SUSPEND",
    "SHOW_LEFT_NOTICE",
    "QR_EXPIRE_ON",
    "ARCHIVE_PROFILE",
    "REVOKE_EDIT",
]


class OffboardRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actions: list[OffboardActionCode] = Field(default_factory=list, max_length=6)
    reason: str = Field(min_length=1, max_length=500)
    effective_date: date
    # Bắt buộc khi chọn QR_EXPIRE_ON.
    qr_expires_at: datetime | None = None

    @field_validator("reason")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Cần nhập lý do")
        return v

    @field_validator("actions")
    @classmethod
    def _unique(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(v))


class OffboardingActionOut(BaseModel):
    id: uuid.UUID
    action: str
    reason: str | None
    effective_date: date
    actor_id: uuid.UUID
    actor_name: str | None
    profile_id: uuid.UUID | None
    created_at: datetime


class OffboardResult(BaseModel):
    member: MemberOut
    profile_id: uuid.UUID | None
    profile_status: str | None
    public_mode: str | None
    employee_can_edit: bool | None
    qr_status: str | None
    qr_expires_at: datetime | None
    actions: list[OffboardingActionOut]
