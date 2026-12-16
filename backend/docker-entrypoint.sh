#!/bin/sh
# Chạy migration trước khi khởi động API (RUN_MIGRATIONS=true, mặc định cho service backend).
set -e
if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
  echo "Running database migrations..."
  alembic upgrade head
fi
exec "$@"
