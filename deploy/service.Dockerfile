# Image for one Python service (ingestion, analytics, gateway or ai).
# Build from the repository root: docker build -f deploy/service.Dockerfile --build-arg SERVICE=ai .
# The service sits at /repo/services/<name>, the same layout as the repository, so paths the
# code works out from its own location still resolve.
FROM ghcr.io/astral-sh/uv:python3.11-bookworm-slim

ARG SERVICE
ENV SERVICE_NAME=${SERVICE} \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1

WORKDIR /repo/services/${SERVICE}

# Dependencies first, so code changes don't reinstall them.
COPY services/${SERVICE}/pyproject.toml services/${SERVICE}/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY services/${SERVICE}/ ./
RUN uv sync --frozen --no-dev

# Run as a non-root user; /data holds the SQLite file for ingestion and ai.
RUN useradd --system --no-create-home app && mkdir -p /data && chown app /data
USER app

EXPOSE 8000
CMD ["sh", "-c", "exec .venv/bin/uvicorn ${SERVICE_NAME}.main:app --host 0.0.0.0 --port 8000"]
