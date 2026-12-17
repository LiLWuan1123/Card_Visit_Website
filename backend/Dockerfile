# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
# Tạo sẵn thư mục ảnh tải lên / file PDF và giao cho user `app` (cả dev lẫn prod).
# Volume Docker mới (hoặc còn rỗng) gắn vào đây sẽ nhận quyền sở hữu này; nếu thư mục
# không có sẵn trong image, volume thuộc root và tiến trình chạy bằng `app` không ghi được.
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /app/media /app/private \
    && chown app:app /app/media /app/private

# Cài dependency trước để tận dụng cache khi chỉ sửa code.
COPY pyproject.toml ./
RUN mkdir app && touch app/__init__.py && pip install . && rm -rf app build *.egg-info

# Chromium headless cho xuất PDF danh thiếp (Playwright) + font có đủ dấu tiếng Việt.
# libatomic1: Node đi kèm Playwright (bản mới) cần thư viện này, image slim không có sẵn.
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 fonts-noto-core fonts-liberation fonts-dejavu-core \
    && playwright install --with-deps --only-shell chromium \
    && rm -rf /var/lib/apt/lists/* \
    && chmod -R a+rX /ms-playwright

COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh
ENTRYPOINT ["docker-entrypoint.sh"]
EXPOSE 8000

# ---- Dev: hot reload, có công cụ test ----
FROM base AS dev
RUN pip install ".[dev]"
COPY . .
USER app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# ---- Production ----
FROM base AS prod
COPY . .
RUN pip install --no-deps . && chown -R app:app /app/media /app/private
USER app
CMD ["gunicorn", "app.main:app", "-k", "uvicorn.workers.UvicornWorker", \
     "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-"]
