from typing import Any, Literal

from pydantic import BaseModel

PublicState = Literal[
    "ACTIVE",  # hiển thị danh thiếp
    "INACTIVE",  # QR chưa kích hoạt
    "SUSPENDED",  # QR tạm khóa
    "REVOKED",  # QR đã thu hồi
    "EXPIRED",  # QR hết hạn
    "LEFT_COMPANY",  # nhân viên đã nghỉ (thông báo)
    "UNAVAILABLE",  # hồ sơ bị khóa / lưu trữ / tắt công khai / công ty ngừng hoạt động
    "NOT_FOUND",  # token không tồn tại
]


class PublicField(BaseModel):
    key: str
    group: str  # personal | business | contact | extra
    type: str
    label: dict[str, str]
    value: Any


class PublicCompany(BaseModel):
    name: str
    logo_url: str | None
    website: str | None


class PublicCard(BaseModel):
    """Chỉ dữ liệu được phép công khai. Không chứa UUID nội bộ."""

    full_name: str
    display_name: str | None
    avatar_url: str | None
    position_name: str | None
    department_name: str | None
    company: PublicCompany
    fields: list[PublicField]
    vcard_available: bool


class PublicNotice(BaseModel):
    """Thông tin tối thiểu hiển thị trên trang nhân viên đã nghỉ."""

    full_name: str | None
    company_name: str | None
    company_logo_url: str | None
    company_website: str | None
    message: str | None


class PublicCardResponse(BaseModel):
    state: PublicState
    card: PublicCard | None = None
    notice: PublicNotice | None = None
    support_contact: str | None = None
