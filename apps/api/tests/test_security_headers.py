"""Security headers on every API response (ASVS 5.0 V3.4.1 HSTS and V3.2.1 no content sniffing,
M9a): JSON may not load anything or be framed, and no response is stored by a browser or proxy.
The interactive docs are off unless switched on (local development only): ZAP's findings on that
page were all about Swagger UI loaded from a CDN."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from belegfluss.main import create_app
from belegfluss.settings import Settings

HSTS = "max-age=31536000"
JSON_POLICY = "default-src 'none'; frame-ancestors 'none'"


def test_every_response_has_the_headers_errors_included(client: TestClient) -> None:
    for response in (client.get("/health"), client.get("/me"), client.get("/no-such-page")):
        assert response.status_code in (200, 401, 404), response.status_code
        assert response.headers["strict-transport-security"] == HSTS
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["cache-control"] == "no-store"


def test_json_may_not_load_anything_or_be_framed(client: TestClient) -> None:
    for response in (client.get("/health"), client.get("/me")):
        assert response.headers["content-security-policy"] == JSON_POLICY


def test_the_docs_and_the_schema_are_off_by_default(client: TestClient) -> None:
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


@pytest.fixture
def client_with_docs(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings.model_copy(update={"api_docs": True}))) as client:
        yield client


def test_local_development_can_switch_the_docs_on(client_with_docs: TestClient) -> None:
    assert client_with_docs.get("/docs").status_code == 200
    assert client_with_docs.get("/openapi.json").status_code == 200
