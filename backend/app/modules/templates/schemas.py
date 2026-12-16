"""Cấu hình mẫu danh thiếp (lưu JSONB trong card_template_versions) và schema API.

Mẫu là cấu hình khai báo (bố cục có sẵn + màu + font + danh sách trường), không phải
HTML tùy ý: an toàn (không chèn được mã) và luôn render được ra bản in đúng kích thước.
"""

import re
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

Color = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
FrontLayout = Literal["classic", "centered", "band", "split"]
BackLayout = Literal["qr_right", "qr_center", "logo_center"]
FontFamily = Literal["sans", "serif"]
TemplateScope = Literal["SYSTEM", "COMPANY"]
TemplateStatus = Literal["DRAFT", "ACTIVE", "RETIRED"]

_FIELD_KEY = re.compile(r"^[a-z][a-z0-9_]{0,49}$")
MAX_SIDE_FIELDS = 10


class SideConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    background: Color = "#FFFFFF"
    text_color: Color = "#111827"
    accent_color: Color = "#111827"
    muted_color: Color = "#6B7280"
    font_family: FontFamily = "sans"
    show_logo: bool = True
    show_avatar: bool = False
    # Khung viền mảnh bên trong vùng an toàn.
    border: bool = False
    # Trường hiện trên mặt này, theo thứ tự (khóa trong field_definitions).
    fields: list[str] = Field(default_factory=list, max_length=MAX_SIDE_FIELDS)

    @field_validator("fields")
    @classmethod
    def _keys(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        for key in v:
            if not _FIELD_KEY.match(key):
                raise ValueError(f"Khóa trường không hợp lệ: {key}")
            if key not in out:
                out.append(key)
        return out


class FrontConfig(SideConfig):
    layout: FrontLayout = "classic"
    fields: list[str] = Field(
        default_factory=lambda: ["position_name", "department_name", "phone", "work_email"],
        max_length=MAX_SIDE_FIELDS,
    )


class BackConfig(SideConfig):
    layout: BackLayout = "qr_right"
    fields: list[str] = Field(
        default_factory=lambda: ["company_name", "office_address", "website"],
        max_length=MAX_SIDE_FIELDS,
    )


def _luminance(hex_color: str) -> float:
    def ch(c: int) -> float:
        s = c / 255
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast_ratio(a: str, b: str) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# QR in phải đủ lớn và đủ tương phản để quét ổn định.
QR_MIN_MM = 15
QR_MAX_MM = 30
QR_MIN_CONTRAST = 4.0


class QrConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    side: Literal["front", "back"] = "back"
    size_mm: float = Field(20, ge=QR_MIN_MM, le=QR_MAX_MM)
    dark_color: Color = "#000000"
    light_color: Color = "#FFFFFF"
    caption: str | None = Field(None, max_length=60)

    @model_validator(mode="after")
    def _contrast(self):
        if _luminance(self.dark_color) >= _luminance(self.light_color):
            raise ValueError("Màu chấm QR phải tối hơn màu nền QR")
        if contrast_ratio(self.dark_color, self.light_color) < QR_MIN_CONTRAST:
            raise ValueError("Màu QR không đủ tương phản để quét ổn định (tối thiểu 4:1)")
        return self


class TemplateConfig(BaseModel):
    """Cấu hình đầy đủ của một version mẫu."""

    model_config = ConfigDict(extra="forbid")

    front: FrontConfig = Field(default_factory=FrontConfig)
    back: BackConfig = Field(default_factory=BackConfig)
    qr: QrConfig = Field(default_factory=QrConfig)


def config_of(version) -> TemplateConfig:
    """Đọc cấu hình từ bản ghi CardTemplateVersion (bỏ qua khóa lạ của dữ liệu cũ)."""

    def clean(model, data):
        data = dict(data or {})
        return {k: v for k, v in data.items() if k in model.model_fields}

    return TemplateConfig(
        front=FrontConfig(**clean(FrontConfig, version.front_config)),
        back=BackConfig(**clean(BackConfig, version.back_config)),
        qr=QrConfig(**clean(QrConfig, version.qr_config)),
    )


# ---------------------------------------------------------------- API


class TemplateCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope: TemplateScope
    company_id: uuid.UUID | None = None
    code: str = Field(min_length=1, max_length=50, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(None, max_length=500)
    available_to_all: bool = True
    # Sao chép cấu hình từ version hiện tại của một mẫu có sẵn.
    base_template_id: uuid.UUID | None = None

    @field_validator("code")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.strip().upper()

    @model_validator(mode="after")
    def _scope(self):
        if self.scope == "SYSTEM" and self.company_id is not None:
            raise ValueError("Mẫu chung không gắn công ty")
        if self.scope == "COMPANY" and self.company_id is None:
            raise ValueError("Mẫu riêng phải chọn công ty")
        return self


class TemplateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=500)
    available_to_all: bool | None = None
    sort_order: int | None = Field(None, ge=0, le=100000)
    status: Literal["ACTIVE", "RETIRED"] | None = None


class VersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Sao chép từ version này (mặc định: version hiện tại).
    from_version_id: uuid.UUID | None = None


class VersionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    config: TemplateConfig
    change_note: str | None = Field(None, max_length=500)


class PublishRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Chuyển luôn các hồ sơ đang dùng version cũ của mẫu này sang version mới
    # (tạo phiên bản hồ sơ TEMPLATE_CHANGE). Mặc định không đổi (X5).
    apply_to_profiles: bool = False


class GrantsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_ids: list[uuid.UUID] = Field(default_factory=list, max_length=1000)


class DefaultTemplateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_id: uuid.UUID | None


class VersionBrief(BaseModel):
    id: uuid.UUID
    version_number: int
    published_at: datetime | None


class VersionOut(VersionBrief):
    template_id: uuid.UUID
    config: TemplateConfig
    change_note: str | None
    created_at: datetime
    created_by_name: str | None
    is_current: bool
    profile_count: int


class TemplateOut(BaseModel):
    id: uuid.UUID
    scope: str
    company_id: uuid.UUID | None
    company_name: str | None
    code: str
    name: str
    description: str | None
    status: str
    available_to_all: bool
    sort_order: int
    current_version: VersionBrief | None
    draft_version: VersionBrief | None
    granted_company_ids: list[uuid.UUID]
    profile_count: int
    created_at: datetime
    updated_at: datetime


class TemplateDetail(TemplateOut):
    versions: list[VersionOut]


class AvailableTemplate(BaseModel):
    """Mẫu một công ty được dùng (mẫu riêng + mẫu chung được cấp), version mới nhất."""

    template_id: uuid.UUID
    code: str
    name: str
    description: str | None
    scope: str
    version_id: uuid.UUID
    version_number: int
    is_default: bool


class PreviewData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    personal: dict = Field(default_factory=dict)
    contact: dict = Field(default_factory=dict)
    extra: dict = Field(default_factory=dict)
    visibility: dict = Field(default_factory=dict)


class PreviewRequest(BaseModel):
    """Xem trước 2 mặt.

    - Từ form hồ sơ: company_id (+ user_id khi Super Admin tạo hộ, hoặc profile_id khi sửa),
      data chưa lưu, danh sách version mẫu cần xem.
    - Từ trình sửa mẫu (Super Admin): config chưa lưu, dữ liệu mẫu hoặc của một hồ sơ.
    """

    model_config = ConfigDict(extra="forbid")

    company_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    profile_id: uuid.UUID | None = None
    brand_id: uuid.UUID | None = None
    data: PreviewData | None = None
    template_version_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    config: TemplateConfig | None = None
    bleed_mm: float = Field(0, ge=0, le=5)
    guides: bool = False


class PreviewItem(BaseModel):
    template_version_id: uuid.UUID | None
    front_html: str
    back_html: str
    warnings: list[str] = Field(default_factory=list)


class PreviewResponse(BaseModel):
    items: list[PreviewItem]
