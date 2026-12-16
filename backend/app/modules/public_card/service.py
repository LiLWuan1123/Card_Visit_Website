"""Trang danh thiếp công khai: xác định trạng thái theo token, lọc trường công khai, vCard.

Thứ tự kiểm tra (trạng thái QR độc lập với hồ sơ):
1. Token không tồn tại ⇒ NOT_FOUND
2. QR REVOKED ⇒ REVOKED; QR quá hạn (kiểm tra trực tiếp expires_at, X10) ⇒ EXPIRED
3. QR SUSPENDED / INACTIVE ⇒ SUSPENDED / INACTIVE
4. Hồ sơ public_mode = LEFT_COMPANY ⇒ trang thông báo nhân viên đã nghỉ
5. Hồ sơ không ACTIVE, tắt công khai, chưa có phiên bản, công ty ngừng hoạt động ⇒ UNAVAILABLE
6. Còn lại ⇒ ACTIVE: chỉ trường đang bật + công ty cho hiện trên trang QR + người dùng
   không tắt (visibility[key].public) + có giá trị.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.companies.models import Company
from app.modules.organization.models import Brand
from app.modules.profile_fields.service import effective_fields
from app.modules.profiles.models import CardProfile, ProfileVersion
from app.modules.public_card.schemas import (
    PublicCard,
    PublicCardResponse,
    PublicCompany,
    PublicField,
    PublicNotice,
)
from app.modules.qr.models import QrCode, QrScan
from app.modules.qr.service import effective_status
from app.modules.system.settings import get_system_settings

# Trường hiển thị ở phần đầu trang, không lặp lại trong danh sách.
_HEADER_KEYS = {"full_name", "display_name", "avatar_path", "position_name", "department_name"}
# Không bao giờ công khai (dữ liệu nội bộ).
_NEVER_PUBLIC = {"employee_code"}


@dataclass
class Resolved:
    state: str
    qr: QrCode | None = None
    profile: CardProfile | None = None
    version: ProfileVersion | None = None
    company: Company | None = None


def _empty(value) -> bool:
    return value is None or value == "" or value == [] or value == {}


async def resolve(db: AsyncSession, token: str) -> Resolved:
    if not token or len(token) > 64:
        return Resolved("NOT_FOUND")
    qr = await db.scalar(select(QrCode).where(QrCode.token == token))
    if qr is None:
        return Resolved("NOT_FOUND")
    profile = await db.get(CardProfile, qr.profile_id)
    company = await db.get(Company, profile.company_id)
    version = (
        await db.get(ProfileVersion, profile.current_version_id)
        if profile.current_version_id
        else None
    )
    r = Resolved("ACTIVE", qr, profile, version, company)
    status = effective_status(qr)
    if status in ("REVOKED", "EXPIRED", "SUSPENDED", "INACTIVE"):
        r.state = status
    elif profile.public_mode == "LEFT_COMPANY":
        r.state = "LEFT_COMPANY"
    elif (
        profile.status != "ACTIVE"
        or not profile.is_public
        or version is None
        or company.status != "ACTIVE"
    ):
        r.state = "UNAVAILABLE"
    return r


def scan_outcome(state: str) -> str | None:
    if state == "NOT_FOUND":
        return None
    if state == "ACTIVE":
        return "SHOWN"
    if state == "LEFT_COMPANY":
        return "LEFT_NOTICE"
    return "BLOCKED"


def record_scan(
    db: AsyncSession,
    r: Resolved,
    *,
    ip: str | None,
    user_agent: str | None,
    referer: str | None,
) -> None:
    outcome = scan_outcome(r.state)
    if outcome is None or r.qr is None:
        return
    db.add(
        QrScan(
            qr_code_id=r.qr.id,
            company_id=r.profile.company_id,
            ip_address=ip,
            user_agent=user_agent[:500] if user_agent else None,
            referer=referer[:500] if referer else None,
            outcome=outcome,
        )
    )


async def _company_info(db: AsyncSession, r: Resolved) -> PublicCompany:
    company = r.company
    brand = await db.get(Brand, r.profile.brand_id) if r.profile.brand_id else None
    business = (r.version.data if r.version else {}).get("business") or {}
    name = business.get("company_name") or company.display_name or company.name
    logo = (brand.logo_path if brand and brand.logo_path else None) or company.logo_path
    return PublicCompany(name=name, logo_url=logo, website=company.website)


async def public_fields(db: AsyncSession, r: Resolved) -> list[PublicField]:
    data = r.version.data or {}
    visibility = data.get("visibility") or {}
    out = []
    for f in await effective_fields(db, r.profile.company_id):
        if not f.is_enabled or not f.visible_on_public_page or f.field_key in _NEVER_PUBLIC:
            continue
        vis = visibility.get(f.field_key) or {}
        if not vis.get("public", True):
            continue
        value = (data.get(f.group) or {}).get(f.field_key)
        if _empty(value):
            continue
        out.append(
            PublicField(
                key=f.field_key,
                group=f.group,
                type=f.field_type,
                label={k: str(v) for k, v in (f.label_i18n or {}).items()},
                value=value,
            )
        )
    return out


async def build_response(db: AsyncSession, r: Resolved) -> PublicCardResponse:
    settings = await get_system_settings(db)
    if r.state == "ACTIVE":
        fields = await public_fields(db, r)
        by_key = {f.key: f.value for f in fields}
        personal = (r.version.data or {}).get("personal") or {}
        card = PublicCard(
            # Họ tên luôn bật + bắt buộc (danh thiếp phải có tên).
            full_name=personal.get("full_name") or "",
            display_name=by_key.get("display_name"),
            avatar_url=by_key.get("avatar_path"),
            position_name=by_key.get("position_name"),
            department_name=by_key.get("department_name"),
            company=await _company_info(db, r),
            fields=[f for f in fields if f.key not in _HEADER_KEYS],
            vcard_available=True,
        )
        return PublicCardResponse(state="ACTIVE", card=card)
    if r.state == "LEFT_COMPANY":
        personal = ((r.version.data if r.version else None) or {}).get("personal") or {}
        company = await _company_info(db, r)
        return PublicCardResponse(
            state="LEFT_COMPANY",
            notice=PublicNotice(
                full_name=personal.get("full_name"),
                company_name=company.name,
                company_logo_url=company.logo_url,
                company_website=company.website,
                message=settings.left_company_message,
            ),
            support_contact=settings.support_contact,
        )
    return PublicCardResponse(state=r.state, support_contact=settings.support_contact)


# ---------------------------------------------------------------- vCard 3.0


def _esc(value: str) -> str:
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace(",", "\\,")
        .replace(";", "\\;")
    )


def _fold(line: str) -> str:
    """Gập dòng dài > 75 byte theo RFC 6350 (không cắt giữa ký tự UTF-8)."""
    out, cur, size = [], "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > 75:
            out.append(cur)
            cur, size = " ", 1
        cur += ch
        size += n
    out.append(cur)
    return "\r\n".join(out)


def _split_name(full_name: str) -> tuple[str, str]:
    """Tên Việt: họ đứng trước, tên đứng sau cùng."""
    parts = full_name.split()
    if len(parts) <= 1:
        return full_name, ""
    return parts[-1], " ".join(parts[:-1])


def build_vcard(card: PublicCard, public_url: str | None, base_url: str) -> str:
    values = {f.key: f.value for f in card.fields}
    given, family = _split_name(card.full_name)
    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"N:{_esc(family)};{_esc(given)};;;",
        f"FN:{_esc(card.full_name)}",
    ]
    org = _esc(card.company.name)
    if card.department_name:
        org += f";{_esc(card.department_name)}"
    lines.append(f"ORG:{org}")
    if card.position_name:
        lines.append(f"TITLE:{_esc(card.position_name)}")
    if phone := values.get("phone"):
        lines.append(f"TEL;TYPE=CELL,VOICE:{_esc(phone)}")
    if (zalo := values.get("zalo")) and zalo != values.get("phone"):
        lines.append(f"TEL;TYPE=CELL:{_esc(zalo)}")
    if email := values.get("work_email"):
        lines.append(f"EMAIL;TYPE=INTERNET,WORK:{_esc(email)}")
    if website := values.get("website"):
        lines.append(f"URL;TYPE=WORK:{_esc(website)}")
    for key in ("linkedin", "facebook"):
        if url := values.get(key):
            lines.append(f"X-SOCIALPROFILE;TYPE={key}:{_esc(url)}")
    if address := values.get("office_address"):
        lines.append(f"ADR;TYPE=WORK:;;{_esc(address)};;;;")
    if bio := values.get("bio"):
        lines.append(f"NOTE:{_esc(bio)}")
    if card.avatar_url:
        photo = card.avatar_url
        if photo.startswith("/"):
            photo = base_url.rstrip("/") + photo
        lines.append(f"PHOTO;VALUE=URI:{photo}")
    if public_url:
        lines.append(f"URL:{public_url}")
    lines.append("END:VCARD")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"
