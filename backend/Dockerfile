# Savamore API container (used by Render; works on any Docker host).
FROM python:3.12-slim

RUN pip install --no-cache-dir "uv==0.13.7"

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1

# Dependencies first, so code changes don't reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

# One maths thread: on a small slice of a big host, OpenBLAS would otherwise start a thread (and a
# memory buffer) per host core, which made the first forecast crawl and run out of memory.
ENV PATH="/app/.venv/bin:$PATH" \
    SPENDAHEAD_ENVIRONMENT=prod \
    OPENBLAS_NUM_THREADS=1 \
    OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    MALLOC_ARENA_MAX=2

# Non-root user.
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

EXPOSE 8000
# Bring the database schema up to date, then serve. Render sets $PORT.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
