"""Nạp toàn bộ model để Alembic và SQLAlchemy thấy đủ metadata."""

from app.db.base import Base
from app.modules.audit.models import AuditLog
from app.modules.companies.models import Company
from app.modules.exports.models import CardExport, CardExportItem
from app.modules.memberships.models import Membership
from app.modules.offboarding.models import OffboardingAction
from app.modules.organization.models import Brand, Department, Position
from app.modules.profile_fields.models import CompanyFieldSetting, FieldDefinition
from app.modules.profiles.models import CardProfile, ProfileVersion
from app.modules.qr.models import QrCode, QrScan
from app.modules.rbac.models import Permission, Role, RolePermission
from app.modules.system.models import SystemSetting
from app.modules.templates.models import CardTemplate, CardTemplateVersion, CompanyTemplateGrant
from app.modules.users.models import LoginHistory, User, UserSession

__all__ = [
    "Base",
    "AuditLog",
    "Brand",
    "CardExport",
    "CardExportItem",
    "CardProfile",
    "CardTemplate",
    "CardTemplateVersion",
    "Company",
    "CompanyFieldSetting",
    "CompanyTemplateGrant",
    "Department",
    "FieldDefinition",
    "LoginHistory",
    "Membership",
    "OffboardingAction",
    "Permission",
    "Position",
    "ProfileVersion",
    "QrCode",
    "QrScan",
    "Role",
    "RolePermission",
    "SystemSetting",
    "User",
    "UserSession",
]
