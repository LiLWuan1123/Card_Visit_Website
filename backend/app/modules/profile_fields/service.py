"""Cấu hình trường hiệu lực của một công ty + kiểm tra/chuẩn hóa dữ liệu hồ sơ.

Cấu hình hiệu lực = định nghĩa toàn hệ thống (field_definitions) ghép với thiết lập
riêng của công ty (company_field_settings); thiếu thiết lập ⇒ dùng mặc định.
"""

import re
import uuid
from dataclasses import dataclass
from typing import Any

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import BusinessRuleError
from app.modules.profile_fields.models import CompanyFieldSetting, FieldDefinition

# Nhóm dữ liệu trong profile_versions.data (database-design.md mục 5).
GROUP_KEYS = {
    "PERSONAL": "personal",
    "BUSINESS": "business",
    "CONTACT": "contact",
    "EXTRA": "extra",
}
EDITABLE_GROUPS = ("personal", "contact", "extra")
# Trường luôn bật và bắt buộc (danh thiếp phải có tên).
LOCKED_REQUIRED = {"full_name"}

_PHONE_RE = re.compile(r"^\+?[0-9 ().-]{6,20}$")
_URL_RE = re.compile(r"^https?://[^\s/$.?#][^\s]*$", re.IGNORECASE)
_DEFAULT_MAX = {"TEXT": 255, "TEXTAREA": 2000, "IMAGE": 500}


@dataclass
class EffectiveField:
    id: uuid.UUID
    field_key: str
    group_code: str
    field_type: str
    source: str
    label_i18n: dict
    validation_rules: dict
    is_system: bool
    is_enabled: bool
    is_required: bool
    visible_on_card: bool
    visible_on_public_page: bool
    employee_can_edit: bool
    display_order: int
    default_value: Any

    @property
    def group(self) -> str:
        return GROUP_KEYS[self.group_code]

    @property
    def is_input(self) -> bool:
        """Trường do người dùng nhập (nhóm business lấy từ tổ chức)."""
        return self.source == "PROFILE" and self.group in EDITABLE_GROUPS


def _effective(d: FieldDefinition, s: CompanyFieldSetting | None) -> EffectiveField:
    locked = d.field_key in LOCKED_REQUIRED
    return EffectiveField(
        id=d.id,
        field_key=d.field_key,
        group_code=d.group_code,
        field_type=d.field_type,
        source=d.source,
        label_i18n=d.label_i18n or {},
        validation_rules=d.validation_rules or {},
        is_system=d.is_system,
        is_enabled=True if locked else (s.is_enabled if s else True),
        is_required=True if locked else (s.is_required if s else False),
        visible_on_card=s.visible_on_card if s else True,
        visible_on_public_page=s.visible_on_public_page if s else True,
        employee_can_edit=s.employee_can_edit if s else True,
        display_order=s.display_order if s else d.sort_order,
        default_value=s.default_value if s else None,
    )


async def effective_fields(db: AsyncSession, company_id: uuid.UUID) -> list[EffectiveField]:
    rows = (
        await db.execute(
            select(FieldDefinition, CompanyFieldSetting)
            .outerjoin(
                CompanyFieldSetting,
                (CompanyFieldSetting.field_id == FieldDefinition.id)
                & (CompanyFieldSetting.company_id == company_id),
            )
            .order_by(FieldDefinition.sort_order, FieldDefinition.field_key)
        )
    ).all()
    fields = [_effective(d, s) for d, s in rows]
    fields.sort(key=lambda f: (f.display_order, f.field_key))
    return fields


# ---------------------------------------------------------------- kiểm tra giá trị


def _empty(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def _clean_value(f: EffectiveField, value: Any) -> tuple[Any, str | None]:
    """Trả (giá trị đã chuẩn hóa, mã lỗi hoặc None)."""
    rules = f.validation_rules
    t = f.field_type
    if _empty(value):
        return None, None
    if t in ("TEXT", "TEXTAREA", "EMAIL", "PHONE", "URL", "IMAGE", "SELECT"):
        if not isinstance(value, str):
            return None, "INVALID_TYPE"
        value = value.strip()
        if not value:
            return None, None
        max_len = rules.get("max_length", _DEFAULT_MAX.get(t, 255))
        if len(value) > max_len:
            return None, "TOO_LONG"
        if t == "EMAIL":
            try:
                value = validate_email(value, check_deliverability=False).normalized
            except EmailNotValidError:
                return None, "INVALID_EMAIL"
        elif t == "PHONE" and not _PHONE_RE.match(value):
            return None, "INVALID_PHONE"
        elif t == "URL" and not _URL_RE.match(value):
            return None, "INVALID_URL"
        elif t == "SELECT" and value not in (rules.get("options") or []):
            return None, "INVALID_OPTION"
        return value, None
    max_items = rules.get("max_items", 20)
    if t == "MULTI_TEXT":
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            return None, "INVALID_TYPE"
        items = [v.strip() for v in value if v.strip()]
        if len(items) > max_items:
            return None, "TOO_MANY_ITEMS"
        if any(len(v) > 200 for v in items):
            return None, "TOO_LONG"
        return items or None, None
    if t == "LINKS":
        if not isinstance(value, list):
            return None, "INVALID_TYPE"
        links = []
        for item in value:
            if not isinstance(item, dict):
                return None, "INVALID_TYPE"
            label = str(item.get("label") or "").strip()
            url = str(item.get("url") or "").strip()
            if not label and not url:
                continue
            if not url or not _URL_RE.match(url) or len(url) > 500 or len(label) > 100:
                return None, "INVALID_URL"
            links.append({"label": label or url, "url": url})
        if len(links) > max_items:
            return None, "TOO_MANY_ITEMS"
        return links or None, None
    return None, "INVALID_TYPE"


def _empty_for(f: EffectiveField) -> Any:
    return [] if f.field_type in ("MULTI_TEXT", "LINKS") else None


def build_profile_data(
    fields: list[EffectiveField],
    submitted: dict,
    previous: dict | None,
    business: dict,
    *,
    is_admin: bool,
) -> dict:
    """Ghép dữ liệu người dùng gửi thành snapshot hợp lệ cho một phiên bản mới.

    - Nhóm business luôn lấy từ tổ chức (`business`), bỏ qua dữ liệu gửi lên.
    - Trường bị tắt: bỏ đi. Khóa không tồn tại: lỗi UNKNOWN_FIELD.
    - Nhân viên không được sửa trường `employee_can_edit = false`: giữ giá trị cũ
      (hoặc giá trị mặc định khi tạo mới).
    - Thiếu trường bắt buộc / sai định dạng ⇒ 422 PROFILE_VALIDATION_FAILED, details.fields.
    """
    previous = previous or {}
    by_key = {f.field_key: f for f in fields}
    errors: dict[str, str] = {}

    for group in EDITABLE_GROUPS:
        raw = submitted.get(group) or {}
        if not isinstance(raw, dict):
            errors[group] = "INVALID_TYPE"
            continue
        for key in raw:
            f = by_key.get(key)
            if f is None or f.group != group or not f.is_input:
                errors[key] = "UNKNOWN_FIELD"

    data: dict[str, Any] = {g: {} for g in EDITABLE_GROUPS}
    visibility: dict[str, dict[str, bool]] = {}
    submitted_vis = submitted.get("visibility") or {}
    if not isinstance(submitted_vis, dict):
        submitted_vis = {}
    previous_vis = previous.get("visibility") or {}

    for f in fields:
        if not f.is_enabled:
            continue
        if f.is_input:
            prev_group = previous.get(f.group) or {}
            locked = not is_admin and not f.employee_can_edit
            if locked:
                value = prev_group.get(f.field_key) if previous else f.default_value
            else:
                group = submitted.get(f.group) or {}
                if f.field_key in group:
                    value = group[f.field_key]
                elif previous:
                    value = prev_group.get(f.field_key)
                else:
                    value = f.default_value
            value, err = _clean_value(f, value)
            if err and not locked:
                errors[f.field_key] = err
            elif value is None and f.is_required:
                errors[f.field_key] = "REQUIRED"
            data[f.group][f.field_key] = value if value is not None else _empty_for(f)

        # Hiển thị: người dùng tắt được, nhưng không bật được khi công ty đã tắt.
        vis_in = submitted_vis.get(f.field_key)
        if not isinstance(vis_in, dict):
            vis_in = previous_vis.get(f.field_key) or {}
        visibility[f.field_key] = {
            "card": f.visible_on_card and bool(vis_in.get("card", True)),
            "public": f.visible_on_public_page and bool(vis_in.get("public", True)),
        }

    if errors:
        raise BusinessRuleError(
            "Dữ liệu hồ sơ không hợp lệ",
            code="PROFILE_VALIDATION_FAILED",
            details={"fields": errors},
        )
    data["business"] = business
    data["visibility"] = visibility
    return data
