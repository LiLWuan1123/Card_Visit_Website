"""/audit-logs (chỉ Super Admin)."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import select

from app.api.deps import DB, SuperAdmin
from app.core.pagination import Page, PageParams, page_params, paginate
from app.modules.audit.models import AuditLog
from app.modules.companies.models import Company
from app.modules.users.models import User

router = APIRouter(prefix="/audit-logs", tags=["audit"])


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    action: str
    entity_type: str
    entity_id: uuid.UUID | None
    actor_id: uuid.UUID | None
    actor_name: str | None = None
    actor_email: str | None = None
    company_id: uuid.UUID | None
    company_name: str | None = None
    old_data: dict | None
    new_data: dict | None
    ip_address: str | None
    request_id: str | None

    @field_validator("ip_address", mode="before")
    @classmethod
    def _ip_to_str(cls, v):
        return str(v) if v is not None else None


@router.get("", response_model=Page[AuditLogOut])
async def list_audit_logs(
    admin: SuperAdmin,
    db: DB,
    params: PageParams = Depends(page_params),
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    actor_id: uuid.UUID | None = None,
    company_id: uuid.UUID | None = None,
    action: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> Page[AuditLogOut]:
    stmt = (
        select(AuditLog, User.full_name, User.email, Company.name)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .outerjoin(Company, Company.id == AuditLog.company_id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    )
    filters = {
        AuditLog.entity_type: entity_type,
        AuditLog.entity_id: entity_id,
        AuditLog.actor_id: actor_id,
        AuditLog.company_id: company_id,
        AuditLog.action: action,
    }
    for column, value in filters.items():
        if value is not None:
            stmt = stmt.where(column == value)
    if date_from:
        stmt = stmt.where(AuditLog.created_at >= date_from)
    if date_to:
        stmt = stmt.where(AuditLog.created_at <= date_to)
    rows, total = await paginate(db, stmt, params)
    items = [
        AuditLogOut.model_validate(log).model_copy(
            update={"actor_name": name, "actor_email": email, "company_name": company}
        )
        for log, name, email, company in rows
    ]
    return Page(items=items, page=params.page, page_size=params.page_size, total=total)
