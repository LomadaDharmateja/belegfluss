# syntax=docker/dockerfile:1
# Belegfluss API: FastAPI on Python 3.14. Build context: apps/api

FROM python:3.14-slim@sha256:22eafb370920ad8b429e0aec3fff433e0669968519f5d60469d83729c138b28b AS build
COPY --from=ghcr.io/astral-sh/uv:0.12.1@sha256:cf4eedcaa81655197f625739489effcbe71b61ceb1506f332c3facae5deceded /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Dependencies first (cached layer), then the project itself.
COPY pyproject.toml uv.lock .python-version README.md ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

FROM python:3.14-slim@sha256:22eafb370920ad8b429e0aec3fff433e0669968519f5d60469d83729c138b28b AS runtime
# Security updates of the base image's OS packages, and no package manager in the running image: pip
# isn't used at runtime, and the copies of libraries it bundles are what image scanners flag (M4a).
RUN apt-get update && apt-get upgrade --yes --no-install-recommends && rm -rf /var/lib/apt/lists/* \
    && python -m pip uninstall --yes --quiet pip && rm -rf /usr/local/lib/python3.14/ensurepip \
    && useradd --system --uid 10001 --no-create-home app
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY alembic.ini ./
COPY migrations ./migrations
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s \
  CMD ["python", "-c", "import urllib.request,sys; sys.exit(urllib.request.urlopen('http://127.0.0.1:8000/health').status != 200)"]
# Migrations are their own step (`alembic upgrade head`): the `migrate` service in Compose, a job in
# Azure (ADR-0021). Behind a proxy, FORWARDED_ALLOW_IPS says whose X-Forwarded-* headers to trust.
# No "server: uvicorn" header: it names the stack to a scanner and helps nobody else (M9a, ZAP).
CMD ["uvicorn", "belegfluss.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--no-server-header"]
