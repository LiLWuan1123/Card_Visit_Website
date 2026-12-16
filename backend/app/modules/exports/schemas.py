import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PrintSettings(BaseModel):
    """Thông số in. Khổ thành phẩm cố định 90×54 mm, 2 mặt (mặt trước rồi mặt sau)."""

    model_config = ConfigDict(extra="forbid")

    # Phần nền tràn ra ngoài đường cắt; 0 nếu nhà in không yêu cầu.
    bleed_mm: float = Field(2, ge=0, le=5)
    # Thêm lề trắng có dấu cắt ở 4 góc.
    crop_marks: bool = False


class ExportFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_id: uuid.UUID
    # Chọn đích danh hồ sơ; bỏ trống ⇒ lọc theo phòng ban / chức danh / từ khóa.
    profile_ids: list[uuid.UUID] | None = Field(None, max_length=1000)
    department_ids: list[uuid.UUID] = Field(default_factory=list, max_length=200)
    position_ids: list[uuid.UUID] = Field(default_factory=list, max_length=200)
    q: str | None = Field(None, max_length=100)
    # Áp một mẫu cho cả lô; bỏ trống ⇒ mỗi hồ sơ dùng mẫu của mình.
    template_version_id: uuid.UUID | None = None


class ExportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_id: uuid.UUID
    profile_ids: list[uuid.UUID] = Field(min_length=1, max_length=1000)
    template_version_id: uuid.UUID | None = None
    print_settings: PrintSettings = Field(default_factory=PrintSettings)
    # Bộ lọc đã dùng ở màn hình (chỉ lưu để tra cứu lịch sử).
    filters: dict = Field(default_factory=dict)


class CheckItem(BaseModel):
    membership_id: uuid.UUID
    profile_id: uuid.UUID | None
    user_id: uuid.UUID
    full_name: str
    email: str
    employee_code: str | None
    department_name: str | None
    position_name: str | None
    profile_status: str | None
    qr_status: str | None
    template_version_id: uuid.UUID | None
    template_name: str | None
    eligible: bool
    reasons: list[str]


class CheckResult(BaseModel):
    items: list[CheckItem]
    eligible_count: int
    ineligible_count: int


class ExportItemOut(BaseModel):
    id: uuid.UUID
    profile_id: uuid.UUID
    full_name: str | None
    version_number: int | None
    template_name: str | None
    status: str | None
    error_code: str | None


class ExportOut(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    company_name: str
    export_type: str
    status: str
    total_records: int
    success_records: int
    failed_records: int
    skipped_records: int
    template_name: str | None
    print_settings: dict
    filters: dict
    created_by: uuid.UUID
    created_by_name: str | None
    created_at: datetime
    finished_at: datetime | None
    error_message: str | None
    file_available: bool


class ExportDetail(ExportOut):
    items: list[ExportItemOut]
