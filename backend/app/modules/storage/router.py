"""/uploads/images: upload ảnh (avatar, logo). Kiểm tra định dạng theo nội dung file."""

import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, File, UploadFile, status
from pydantic import BaseModel

from app.api.deps import DB, CurrentAuth
from app.core.config import get_settings
from app.core.errors import BusinessRuleError
from app.modules.system.settings import get_system_settings

router = APIRouter(prefix="/uploads", tags=["uploads"])


class UploadOut(BaseModel):
    path: str
    content_type: str
    size: int


def _sniff(head: bytes) -> tuple[str, str] | None:
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image/png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg", "image/jpeg"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp", "image/webp"
    return None


@router.post("/images", response_model=UploadOut, status_code=status.HTTP_201_CREATED)
async def upload_image(ctx: CurrentAuth, db: DB, file: UploadFile = File(...)) -> UploadOut:
    settings = get_settings()
    max_mb = (await get_system_settings(db)).max_upload_mb
    limit = max_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise BusinessRuleError(
            f"Ảnh tối đa {max_mb} MB",
            code="FILE_TOO_LARGE",
            details={"max_mb": max_mb},
        )
    kind = _sniff(data[:16])
    if kind is None:
        raise BusinessRuleError("Chỉ nhận ảnh PNG, JPEG hoặc WEBP", code="UNSUPPORTED_FILE_TYPE")
    ext, content_type = kind
    now = datetime.now(UTC)
    rel = Path("uploads") / f"{now:%Y}" / f"{now:%m}" / f"{uuid.uuid4().hex}.{ext}"
    target = Path(settings.media_root) / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return UploadOut(
        path=f"{settings.media_url_prefix}/{rel.as_posix()}",
        content_type=content_type,
        size=len(data),
    )
