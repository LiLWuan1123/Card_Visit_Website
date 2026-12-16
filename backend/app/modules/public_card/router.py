"""/public/cards/{token}: trang danh thiếp công khai (không cần đăng nhập).

Luôn trả 200 kèm `state` để trang frontend hiện đúng thông báo; mỗi lần mở trang
(GET JSON) ghi một lượt quét kèm IP. Tải vCard không tính là lượt quét.
"""

import re
import unicodedata
from typing import Annotated

from fastapi import APIRouter, Header, Response

from app.api.deps import DB, Meta
from app.core.errors import NotFoundError
from app.modules.public_card import service
from app.modules.public_card.schemas import PublicCardResponse
from app.modules.qr.service import public_url
from app.modules.system.settings import get_system_settings

router = APIRouter(prefix="/public", tags=["public"])

_NO_INDEX = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"}


@router.get("/cards/{token}", response_model=PublicCardResponse)
async def public_card(
    token: str,
    db: DB,
    meta: Meta,
    response: Response,
    referer: Annotated[str | None, Header()] = None,
    track: bool = True,
) -> PublicCardResponse:
    """`track=false`: không ghi lượt quét (trang tự tải lại khi đổi ngôn ngữ)."""
    r = await service.resolve(db, token)
    if track:
        service.record_scan(db, r, ip=meta.ip_address, user_agent=meta.user_agent, referer=referer)
    out = await service.build_response(db, r)
    await db.commit()
    response.headers.update(_NO_INDEX)
    return out


def _filename(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name.replace("đ", "d").replace("Đ", "D"))
    ascii_name = ascii_name.encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", ascii_name).strip("-")[:60] or "contact"


@router.get(
    "/cards/{token}/vcard",
    response_class=Response,
    responses={200: {"content": {"text/vcard": {}}}},
)
async def public_vcard(token: str, db: DB) -> Response:
    r = await service.resolve(db, token)
    if r.state != "ACTIVE":
        raise NotFoundError("Danh thiếp không còn hiển thị", code="CARD_NOT_AVAILABLE")
    out = await service.build_response(db, r)
    base = (await get_system_settings(db)).public_base_url
    body = service.build_vcard(out.card, public_url(base, token), base)
    return Response(
        content=body.encode("utf-8"),
        media_type="text/vcard; charset=utf-8",
        headers={
            **_NO_INDEX,
            "Content-Disposition": f'attachment; filename="{_filename(out.card.full_name)}.vcf"',
        },
    )
