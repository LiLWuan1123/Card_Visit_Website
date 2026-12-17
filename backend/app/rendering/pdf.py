"""HTML → PDF bằng Chromium headless (Playwright).

Chữ và QR là vector (nét ở mọi độ phân giải); ảnh (logo, avatar) được nhúng nguyên bản
gốc, không bị nén lại. Khổ trang = 90×54 mm + bleed (+ lề dấu cắt nếu có).
"""

import io
from collections.abc import Sequence

from app.core.config import get_settings
from app.rendering.card import PrintSpec


class PdfRenderError(RuntimeError):
    pass


async def html_to_pdf(documents: Sequence[str], spec: PrintSpec) -> list[bytes]:
    """Render nhiều tài liệu HTML trong một phiên Chromium. Trả về PDF tương ứng từng tài liệu."""
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:  # pragma: no cover - thiếu gói trong môi trường
        raise PdfRenderError("Chưa cài Playwright") from exc

    settings = get_settings()
    launch_kwargs: dict = {"headless": True, "args": ["--disable-dev-shm-usage"]}
    if settings.pdf_chromium_path:
        launch_kwargs["executable_path"] = settings.pdf_chromium_path
    out: list[bytes] = []
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(**launch_kwargs)
            try:
                context = await browser.new_context(java_script_enabled=False)
                # Chặn mọi truy cập mạng: ảnh đã được nhúng dạng data URI.
                await context.route(
                    "**/*",
                    lambda route: (
                        route.abort()
                        if not route.request.url.startswith(("data:", "about:"))
                        else route.continue_()
                    ),
                )
                page = await context.new_page()
                for html in documents:
                    await page.set_content(html, wait_until="load")
                    out.append(
                        await page.pdf(
                            width=f"{spec.page_w:g}mm",
                            height=f"{spec.page_h:g}mm",
                            print_background=True,
                            prefer_css_page_size=True,
                            margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
                        )
                    )
            finally:
                await browser.close()
    except PdfRenderError:
        raise
    except Exception as exc:
        raise PdfRenderError(_summarize(exc)) from exc
    return out


def _summarize(exc: Exception) -> str:
    """Rút gọn lỗi Playwright nhưng giữ dòng đầu và các dòng log lỗi của trình duyệt
    (lý do thật thường nằm ở cuối, sau danh sách tham số dòng lệnh rất dài)."""
    lines = [ln.strip().lstrip("- ") for ln in str(exc).splitlines() if ln.strip()]
    if not lines:
        return type(exc).__name__
    errs = [ln[:300] for ln in lines[1:] if "[err]" in ln or "error" in ln.lower()]
    keep = [lines[0][:300], *errs]
    return "\n".join(dict.fromkeys(keep))[:1500]


def merge_pdfs(parts: Sequence[bytes]) -> bytes:
    from pypdf import PdfWriter

    writer = PdfWriter()
    for part in parts:
        writer.append(io.BytesIO(part))
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()
