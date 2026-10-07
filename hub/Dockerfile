# syntax=docker/dockerfile:1.7
# Agent Hub image: one image for the web app (gunicorn), the scheduler and migrations.

ARG PYTHON_IMAGE=python:3.14.8-slim-trixie
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.12.23

FROM ${UV_IMAGE} AS uv

# ---------- build: resolve and install dependencies into /app/.venv ----------
FROM ${PYTHON_IMAGE} AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    UV_PYTHON_DOWNLOADS=0
WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project
COPY pyproject.toml uv.lock gunicorn.conf.py alembic.ini ./
COPY agent_hub ./agent_hub
COPY cli ./cli
COPY installer ./installer
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable

# ---------- runtime ----------
FROM ${PYTHON_IMAGE} AS runtime
ARG VERSION=dev
LABEL org.opencontainers.image.title="agent-hub" \
      org.opencontainers.image.source="https://github.com/juxhinxhihani/ai-agents" \
      org.opencontainers.image.version="${VERSION}"

# pip is not used at runtime (the app runs from the uv venv); removing it drops its vendored deps.
RUN python -m pip uninstall --yes --quiet pip \
 && groupadd --system --gid 10001 app \
 && useradd --system --gid 10001 --uid 10001 --no-create-home --shell /usr/sbin/nologin app \
 && mkdir -p /data/storage && chown -R app:app /data

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    STORAGE_DIR=/data/storage

WORKDIR /app
COPY --from=build --chown=root:root /app /app

USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else 1)"]

CMD ["gunicorn", "-c", "/app/gunicorn.conf.py", "agent_hub.asgi:app"]
