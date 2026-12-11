"""Security headers on every API response (ASVS 5.0 V3.4.1 HSTS and V3.2.1 no content sniffing,
M9a). JSON may not load anything or be framed. The interactive docs (/docs) load Swagger UI from a
CDN, so the strict content policy is for JSON responses only."""

from fastapi.testclient import TestClient

HSTS = "max-age=31536000"
JSON_POLICY = "default-src 'none'; frame-ancestors 'none'"


def test_every_response_has_hsts_and_nosniff_errors_included(client: TestClient) -> None:
    for response in (client.get("/health"), client.get("/me"), client.get("/docs")):
        assert response.status_code in (200, 401), response.status_code
        assert response.headers["strict-transport-security"] == HSTS
        assert response.headers["x-content-type-options"] == "nosniff"


def test_json_may_not_load_anything_or_be_framed(client: TestClient) -> None:
    for response in (client.get("/health"), client.get("/me")):
        assert response.headers["content-security-policy"] == JSON_POLICY


def test_the_docs_page_keeps_working(client: TestClient) -> None:
    response = client.get("/docs")
    assert response.status_code == 200
    assert "content-security-policy" not in response.headers
