"""Application factory. Run with: uvicorn belegfluss.main:create_app --factory"""

import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from belegfluss import __version__, mail
from belegfluss.auth import JwksKeySource, TokenVerifier
from belegfluss.db import make_session_factory
from belegfluss.errors import AppError, handle_app_error
from belegfluss.queue import DocumentQueue
from belegfluss.routes import (
    automation,
    documents,
    email,
    export,
    inbound,
    me,
    organization,
    public,
)
from belegfluss.schemas import HealthOut
from belegfluss.settings import Settings
from belegfluss.storage import BlobStore
from belegfluss.telemetry import FASTAPI_OWN_TELEMETRY_OFF, instrument_api, setup_telemetry

# Log format without request bodies. Rule for all code: never log file names or invoice content.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
# The Azure SDK logs every HTTP request with headers at INFO: noise (also from the telemetry
# exporter's own uploads), and storage paths. Same as the worker and the sweep.
logging.getLogger("azure").setLevel(logging.WARNING)


# Security headers (M9a): browsers keep to HTTPS for a year, and JSON is never rendered as a page.
HSTS = "max-age=31536000"
JSON_POLICY = "default-src 'none'; frame-ancestors 'none'"


def create_app(settings: Settings | None = None, verifier: TokenVerifier | None = None) -> FastAPI:
    settings = settings or Settings()
    docs = settings.api_docs
    app = FastAPI(
        title="Belegfluss API",
        version=__version__,
        telemetry=FASTAPI_OWN_TELEMETRY_OFF,
        docs_url="/docs" if docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if docs else None,
    )
    if setup_telemetry():
        instrument_api(app)

    app.state.settings = settings
    app.state.engine, app.state.session_factory = make_session_factory(
        settings.database_url, settings.database_entra_auth
    )
    app.state.blob_store = BlobStore.from_settings(settings)
    app.state.queue = DocumentQueue.from_settings(settings)
    app.state.email_sender = mail.sender_from_settings(settings)  # None = email out is off
    app.state.verifier = verifier or TokenVerifier(
        JwksKeySource(settings.auth_jwks_url),
        issuer=settings.auth_issuer,
        audience=settings.auth_audience,
        required_scope=settings.auth_required_scope,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.add_exception_handler(AppError, handle_app_error)

    # ASVS 5.0 V3.4.1 and V3.2.1 (M9a). Added last, so it wraps everything, errors included.
    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers["Strict-Transport-Security"] = HSTS
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"  # answers carry user data
        if response.headers.get("content-type", "").startswith("application/json"):
            response.headers["Content-Security-Policy"] = JSON_POLICY
        return response

    @app.get("/health", response_model=HealthOut, tags=["health"])
    def health() -> HealthOut:
        return HealthOut(status="ok")

    app.include_router(organization.router)
    app.include_router(me.router)
    app.include_router(documents.router)
    app.include_router(export.router)
    app.include_router(inbound.router)
    app.include_router(automation.router)
    app.include_router(email.router)
    app.include_router(public.router)
    return app
