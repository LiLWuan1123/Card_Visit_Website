"""/system/settings: Cài đặt hệ thống (chỉ Super Admin)."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.deps import DB, Meta, SuperAdmin
from app.modules.audit import service as audit
from app.modules.system.settings import (
    SystemSettings,
    SystemSettingsUpdate,
    defaults,
    get_system_settings,
    update_system_settings,
)

router = APIRouter(prefix="/system", tags=["system"])


class SystemSettingsOut(BaseModel):
    values: SystemSettings
    defaults: SystemSettings


@router.get("/settings", response_model=SystemSettingsOut)
async def read_settings(admin: SuperAdmin, db: DB) -> SystemSettingsOut:
    return SystemSettingsOut(
        values=await get_system_settings(db), defaults=SystemSettings(**defaults())
    )


@router.patch("/settings", response_model=SystemSettingsOut)
async def patch_settings(
    body: SystemSettingsUpdate, admin: SuperAdmin, db: DB, meta: Meta
) -> SystemSettingsOut:
    changes = {k: getattr(body, k) for k in body.model_fields_set}
    old, new = await update_system_settings(db, changes, admin.user_id)
    if new:
        await audit.record(
            db,
            actor_id=admin.user_id,
            action="system.settings",
            entity_type="system_settings",
            old_data=old,
            new_data=new,
            meta=meta,
        )
    await db.commit()
    return await read_settings(admin, db)
