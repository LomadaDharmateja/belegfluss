"""One organisation must never see or change another organisation's documents (ADR-0013)."""

import uuid
from collections.abc import Callable

from fastapi.testclient import TestClient

from tests.conftest import SignedInUser

PDF = b"%PDF-1.7\n%%EOF\n"


def _upload(client: TestClient, user: SignedInUser) -> str:
    response = client.post(
        f"/orgs/{user.org_id}/documents",
        headers=user.headers,
        files={"file": ("a.pdf", PDF, "application/pdf")},
    )
    assert response.status_code == 201
    return str(response.json()["document"]["id"])


def test_other_user_cannot_list_documents(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    alice, bob = sign_in(), sign_in()
    _upload(client, alice)
    response = client.get(f"/orgs/{alice.org_id}/documents", headers=bob.headers)
    assert response.status_code == 404
    assert response.json()["code"] == "org.not_found"


def test_other_user_cannot_read_a_document(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    alice, bob = sign_in(), sign_in()
    doc_id = _upload(client, alice)
    via_alices_org = client.get(f"/orgs/{alice.org_id}/documents/{doc_id}", headers=bob.headers)
    via_bobs_org = client.get(f"/orgs/{bob.org_id}/documents/{doc_id}", headers=bob.headers)
    assert via_alices_org.status_code == 404
    assert via_bobs_org.status_code == 404
    assert via_bobs_org.json()["code"] == "document.not_found"


def test_other_user_cannot_upload_into_an_org(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    alice, bob = sign_in(), sign_in()
    response = client.post(
        f"/orgs/{alice.org_id}/documents",
        headers=bob.headers,
        files={"file": ("x.pdf", PDF, "application/pdf")},
    )
    assert response.status_code == 404
    assert client.get(f"/orgs/{alice.org_id}/documents", headers=alice.headers).json() == []


def test_same_file_in_two_orgs_is_two_documents(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    alice, bob = sign_in(), sign_in()
    assert _upload(client, alice) != _upload(client, bob)


def test_unknown_org_is_404(client: TestClient, sign_in: Callable[[], SignedInUser]) -> None:
    alice = sign_in()
    response = client.get(f"/orgs/{uuid.uuid4()}/documents", headers=alice.headers)
    assert response.status_code == 404


def test_owner_still_sees_own_document(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    alice, _bob = sign_in(), sign_in()
    doc_id = _upload(client, alice)
    response = client.get(f"/orgs/{alice.org_id}/documents/{doc_id}", headers=alice.headers)
    assert response.status_code == 200


# --- Every route, from the API's own schema (M9a) ---
#
# Routes without an organisation in their path: the user's own data (/me), token links (/public),
# the n8n webhook with its key (/automation) and the health check. Anything else must be an
# organisation route. A new route that fits neither list fails here until someone decides.
NOT_ORG_ROUTES = ("/me", "/public/", "/automation/", "/health")


def _org_routes(client: TestClient) -> list[tuple[str, str]]:
    paths = client.app.openapi()["paths"]  # type: ignore[attr-defined]
    routes = [(method.upper(), path) for path, ops in paths.items() for method in ops]
    strays = [r for r in routes if "{org_id}" not in r[1] and not r[1].startswith(NOT_ORG_ROUTES)]
    assert strays == [], "a route is neither organisation-scoped nor on the known list"
    return [r for r in routes if "{org_id}" in r[1]]


def test_every_organisation_route_answers_404_to_a_non_member(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    owner, stranger = sign_in(), sign_in()
    routes = _org_routes(client)
    assert len(routes) >= 14  # the schema had 14 on 2026-12-11; an empty list would prove nothing
    for method, path in routes:
        url = path.replace("{org_id}", owner.org_id)
        url = url.replace("{document_id}", str(uuid.uuid4())).replace("{kind}", "notes")
        response = client.request(method, url, headers=stranger.headers)
        assert (response.status_code, response.json().get("code")) == (404, "org.not_found"), (
            method,
            path,
        )
