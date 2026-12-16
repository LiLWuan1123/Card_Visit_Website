"""Gom router của các module dưới prefix /api/v1."""

from fastapi import APIRouter

from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.companies.router import router as companies_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.exports.router import router as exports_router
from app.modules.memberships.router import router as members_router
from app.modules.offboarding.router import router as offboarding_router
from app.modules.organization.router import router as organization_router
from app.modules.profile_fields.router import router as profile_fields_router
from app.modules.profiles.router import router as profiles_router
from app.modules.public_card.router import router as public_router
from app.modules.qr.router import router as qr_router
from app.modules.rbac.router import router as rbac_router
from app.modules.reports.router import router as reports_router
from app.modules.storage.router import router as uploads_router
from app.modules.system.router import router as system_router
from app.modules.system.settings_router import router as settings_router
from app.modules.templates.router import router as templates_router
from app.modules.users.router import router as users_router

api_router = APIRouter()
api_router.include_router(system_router)
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(companies_router)
api_router.include_router(organization_router)
api_router.include_router(members_router)
api_router.include_router(rbac_router)
api_router.include_router(audit_router)
api_router.include_router(dashboard_router)
api_router.include_router(uploads_router)
api_router.include_router(profile_fields_router)
api_router.include_router(profiles_router)
api_router.include_router(qr_router)
api_router.include_router(offboarding_router)
api_router.include_router(public_router)
api_router.include_router(settings_router)
api_router.include_router(templates_router)
api_router.include_router(exports_router)
api_router.include_router(reports_router)
