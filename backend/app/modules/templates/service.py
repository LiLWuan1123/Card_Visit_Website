"""Nghiệp vụ mẫu danh thiếp: mẫu công ty được dùng, mẫu mặc định, kiểm tra lựa chọn,
dựng dữ liệu render cho xem trước / PDF.

Quy tắc:
- Công ty dùng được: mẫu riêng của công ty + mẫu chung (available_to_all hoặc được cấp),
  trạng thái ACTIVE và đã có version phát hành. Luôn chọn version MỚI NHẤT của mẫu.
- Hồ sơ giữ nguyên version mẫu đã chọn (X5): phát hành version mới không đổi hồ sơ cũ
  trừ khi Super Admin chủ động áp dụng; mẫu bị ngừng dùng thì hồ sơ đang dùng vẫn giữ.
- Hồ sơ chưa chọn mẫu (template_version_id rỗng) ⇒ dùng mẫu mặc định của công ty.
"""

import base64
import mimetypes
import uuid
from pathlib import Path

from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import BusinessRuleError
from app.modules.companies.models import Company
from app.modules.organization.models import Brand
from app.modules.profile_fields.service import effective_fields
from app.modules.templates.models import CardTemplate, CardTemplateVersion, CompanyTemplateGrant
from app.modules.templates.schemas import TemplateConfig, config_of
from app.rendering.card import CardData, PrintSpec, build_card_data, render_side


def available_condition(company_id: uuid.UUID):
    """Điều kiện SQL: mẫu công ty `company_id` được dùng."""
    granted = exists().where(
        CompanyTemplateGrant.template_id == CardTemplate.id,
        CompanyTemplateGrant.company_id == company_id,
    )
    return (
        (CardTemplate.status == "ACTIVE")
        & CardTemplate.current_version_id.is_not(None)
        & or_(
            (CardTemplate.scope == "COMPANY") & (CardTemplate.company_id == company_id),
            (CardTemplate.scope == "SYSTEM") & (CardTemplate.available_to_all | granted),
        )
    )


async def available_templates(
    db: AsyncSession, company_id: uuid.UUID
) -> list[tuple[CardTemplate, CardTemplateVersion]]:
    rows = (
        await db.execute(
            select(CardTemplate, CardTemplateVersion)
            .join(CardTemplateVersion, CardTemplateVersion.id == CardTemplate.current_version_id)
            .where(available_condition(company_id))
            .order_by(
                # Mẫu riêng công ty lên trước.
                (CardTemplate.scope == "SYSTEM"),
                CardTemplate.sort_order,
                CardTemplate.name,
            )
        )
    ).all()
    return [(t, v) for t, v in rows]


async def default_template_version(
    db: AsyncSession, company: Company
) -> CardTemplateVersion | None:
    """Version mới nhất của mẫu mặc định công ty; chưa đặt / không còn dùng được ⇒ mẫu đầu tiên."""
    available = await available_templates(db, company.id)
    if not available:
        return None
    for t, v in available:
        if t.id == company.default_template_id:
            return v
    return available[0][1]


async def is_available(db: AsyncSession, company_id: uuid.UUID, template_id: uuid.UUID) -> bool:
    return bool(
        await db.scalar(
            select(CardTemplate.id).where(
                CardTemplate.id == template_id, available_condition(company_id)
            )
        )
    )


def template_unavailable() -> BusinessRuleError:
    return BusinessRuleError(
        "Mẫu danh thiếp không hợp lệ hoặc công ty không được dùng mẫu này",
        code="TEMPLATE_NOT_AVAILABLE",
    )


async def ensure_selectable(
    db: AsyncSession,
    company_id: uuid.UUID,
    template_version_id: uuid.UUID,
    *,
    keep_id: uuid.UUID | None = None,
) -> CardTemplateVersion:
    """Version mẫu được chọn cho hồ sơ: version hiện tại của mẫu công ty được dùng.

    `keep_id`: version hồ sơ đang dùng – luôn được giữ (kể cả mẫu đã ngừng dùng).
    """
    version = await db.get(CardTemplateVersion, template_version_id)
    if version is None or version.published_at is None:
        raise template_unavailable()
    if template_version_id == keep_id:
        return version
    template = await db.get(CardTemplate, version.template_id)
    if template.current_version_id != version.id or not await is_available(
        db, company_id, template.id
    ):
        raise template_unavailable()
    return version


async def resolve_version(
    db: AsyncSession, company: Company, template_version_id: uuid.UUID | None
) -> CardTemplateVersion | None:
    if template_version_id:
        return await db.get(CardTemplateVersion, template_version_id)
    return await default_template_version(db, company)


# ---------------------------------------------------------------- dữ liệu render


def asset_src(path: str | None, *, inline: bool) -> str | None:
    """Đường dẫn ảnh dùng trong HTML.

    - Xem trước (inline=False): giữ đường dẫn /media/... (cùng domain) hoặc URL https.
    - PDF (inline=True): đọc file trong media_root và nhúng data URI; Chromium không được
      truy cập mạng, nên URL ngoài bị bỏ qua.
    """
    if not path or not isinstance(path, str):
        return None
    settings = get_settings()
    prefix = settings.media_url_prefix.rstrip("/") + "/"
    if not inline:
        if path.startswith(prefix) or path.startswith("https://") or path.startswith("http://"):
            return path
        return None
    if not path.startswith(prefix):
        return None
    root = Path(settings.media_root).resolve()
    target = (root / path[len(prefix) :]).resolve()
    if root not in target.parents or not target.is_file():
        return None
    mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
    if not mime.startswith("image/"):
        return None
    return f"data:{mime};base64,{base64.b64encode(target.read_bytes()).decode()}"


async def logo_path(db: AsyncSession, company: Company | None, brand_id: uuid.UUID | None):
    brand = await db.get(Brand, brand_id) if brand_id else None
    if brand and brand.logo_path:
        return brand.logo_path
    return company.logo_path if company else None


async def card_data(
    db: AsyncSession,
    *,
    company: Company | None,
    data: dict,
    brand_id: uuid.UUID | None,
    qr_url: str | None,
    inline: bool,
    fields=None,
) -> CardData:
    if fields is None:
        fields = await effective_fields(db, company.id) if company else sample_fields()
    return build_card_data(
        data,
        fields,
        logo_src=asset_src(await logo_path(db, company, brand_id), inline=inline),
        avatar_src=asset_src(
            ((data or {}).get("personal") or {}).get("avatar_path"), inline=inline
        ),
        qr_url=qr_url,
    )


def render_pair(
    card: CardData, config: TemplateConfig, spec: PrintSpec, *, fallback_company: str | None = None
) -> tuple[str, str]:
    return (
        render_side(card, config, "front", spec, fallback_company=fallback_company),
        render_side(card, config, "back", spec, fallback_company=fallback_company),
    )


def version_config(version: CardTemplateVersion | None) -> TemplateConfig:
    return config_of(version) if version is not None else TemplateConfig()


# ---------------------------------------------------------------- dữ liệu mẫu (trình sửa mẫu)

SAMPLE_DATA = {
    "personal": {"full_name": "Nguyễn Minh Anh", "avatar_path": None},
    "business": {
        "company_name": "Công ty Cổ phần Mẫu",
        "brand_name": None,
        "department_name": "Phòng Kinh doanh",
        "position_name": "Giám đốc Kinh doanh",
        "employee_code": "NV-0001",
        "office_address": "123 Nguyễn Huệ, Quận 1, TP. Hồ Chí Minh",
    },
    "contact": {
        "phone": "0901 234 567",
        "work_email": "minhanh@congtymau.vn",
        "website": "https://congtymau.vn",
        "zalo": "0901 234 567",
    },
    "extra": {},
    "visibility": {},
}


def sample_fields():
    """Cấu hình trường mặc định khi xem trước không gắn công ty."""
    from app.modules.profile_fields.service import EffectiveField

    spec = [
        ("full_name", "PERSONAL", "TEXT"),
        ("avatar_path", "PERSONAL", "IMAGE"),
        ("company_name", "BUSINESS", "TEXT"),
        ("brand_name", "BUSINESS", "TEXT"),
        ("department_name", "BUSINESS", "TEXT"),
        ("position_name", "BUSINESS", "TEXT"),
        ("office_address", "BUSINESS", "TEXT"),
        ("phone", "CONTACT", "PHONE"),
        ("work_email", "CONTACT", "EMAIL"),
        ("website", "CONTACT", "URL"),
        ("zalo", "CONTACT", "PHONE"),
    ]
    return [
        EffectiveField(
            id=uuid.uuid4(),
            field_key=k,
            group_code=g,
            field_type=t,
            source="PROFILE",
            label_i18n={},
            validation_rules={},
            is_system=True,
            is_enabled=True,
            is_required=False,
            visible_on_card=True,
            visible_on_public_page=True,
            employee_can_edit=True,
            display_order=i,
            default_value=None,
        )
        for i, (k, g, t) in enumerate(spec)
    ]
