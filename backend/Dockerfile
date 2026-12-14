# Ashwas API and reminder worker (same image, different command).
FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
WORKDIR /app/backend
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/ ./
COPY supabase-ca.crt /app/supabase-ca.crt
ENV TZ=Asia/Dhaka
RUN useradd --system --uid 10001 ashwas && chown -R ashwas /app
USER ashwas
ENV PATH="/app/backend/.venv/bin:$PATH"
EXPOSE 8000
# Restricted Supabase runtime roles use a separately migrated schema.
CMD ["sh", "-c", "if [ \"$SKIP_MIGRATIONS\" != true ]; then alembic upgrade head || exit 1; fi; exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --proxy-headers --forwarded-allow-ips=${TRUSTED_PROXIES:-127.0.0.1}"]
