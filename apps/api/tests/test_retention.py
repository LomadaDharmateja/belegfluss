"""Retention per organisation (M9b, GDPR Art. 5(1)(e) storage limitation): documents can be
deleted automatically some months after their upload. Off by default (the owner's decision,
2026-12-11): users must keep invoices for 8 years themselves, and Belegfluss isn't their archive."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from azure.core.exceptions import ServiceRequestError
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from belegfluss.models import AuditEvent, Document
from belegfluss.retention import expire_documents
from tests.conftest import SignedInUser, system_sessions
from tests.test_upload import PDF

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


def _url(user: SignedInUser) -> str:
    return f"/orgs/{user.org_id}/retention"


def _upload(client: TestClient, user: SignedInUser, marker: bytes) -> uuid.UUID:
    response = client.post(
        f"/orgs/{user.org_id}/documents",
        headers=user.headers,
        files={"file": ("a.pdf", PDF + marker, "application/pdf")},
    )
    assert response.status_code == 201, response.text
    return uuid.UUID(response.json()["document"]["id"])


def _uploaded_days_ago(client: TestClient, document_id: uuid.UUID, days: int) -> None:
    with system_sessions(client.app.state).begin() as session:  # type: ignore[attr-defined]
        session.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(created_at=NOW - timedelta(days=days))
        )


def _expire(client: TestClient) -> int:
    state = client.app.state  # type: ignore[attr-defined]
    return expire_documents(system_sessions(state), state.blob_store, NOW)


def _exists(client: TestClient, document_id: uuid.UUID) -> bool:
    with system_sessions(client.app.state)() as session:  # type: ignore[attr-defined]
        return session.get(Document, document_id) is not None


def test_retention_is_off_by_default(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    response = client.get(_url(user), headers=user.headers)
    assert (response.status_code, response.json()) == (200, {"months": None})


def test_a_member_can_choose_3_6_12_or_24_months_or_off(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    for months in (3, 6, 12, 24, None):
        assert (
            client.put(_url(user), json={"months": months}, headers=user.headers).status_code == 204
        )
        assert client.get(_url(user), headers=user.headers).json() == {"months": months}


@pytest.mark.parametrize("months", [0, 1, 7, 120, -3])
def test_other_periods_are_refused(
    client: TestClient, sign_in: Callable[[], SignedInUser], months: int
) -> None:
    user = sign_in()
    response = client.put(_url(user), json={"months": months}, headers=user.headers)
    assert response.status_code == 422


def test_changing_it_is_audited(client: TestClient, sign_in: Callable[[], SignedInUser]) -> None:
    user = sign_in()
    client.put(_url(user), json={"months": 12}, headers=user.headers)
    with system_sessions(client.app.state)() as session:  # type: ignore[attr-defined]
        actors = session.scalars(
            select(AuditEvent.actor_user_id).where(
                AuditEvent.org_id == uuid.UUID(user.org_id),
                AuditEvent.action == "retention.changed",
            )
        ).all()
    assert actors == [uuid.UUID(user.user_id)]


def test_the_sweep_deletes_only_documents_older_than_the_period(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    client.put(_url(user), json={"months": 6}, headers=user.headers)
    old, recent = _upload(client, user, b"old"), _upload(client, user, b"recent")
    _uploaded_days_ago(client, old, 7 * 31)
    _uploaded_days_ago(client, recent, 5 * 31)

    assert _expire(client) == 1

    assert not _exists(client, old) and _exists(client, recent)
    with system_sessions(client.app.state)() as session:  # type: ignore[attr-defined]
        event = session.scalars(
            select(AuditEvent).where(AuditEvent.action == "document.expired")
        ).one()
    assert (event.org_id, event.target_id, event.actor_user_id) == (
        uuid.UUID(user.org_id),
        old,
        None,
    )
    store = client.app.state.blob_store  # type: ignore[attr-defined]
    assert len(store.blob_names(store.org_prefix(uuid.UUID(user.org_id)))) == 1  # the file went too


def test_nothing_is_deleted_while_retention_is_off(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    document = _upload(client, user, b"kept")
    _uploaded_days_ago(client, document, 30 * 31)
    assert _expire(client) == 0
    assert _exists(client, document)


def test_a_file_that_cant_be_deleted_keeps_its_document_for_the_next_run(
    client: TestClient, sign_in: Callable[[], SignedInUser], monkeypatch: pytest.MonkeyPatch
) -> None:
    user = sign_in()
    client.put(_url(user), json={"months": 3}, headers=user.headers)
    document = _upload(client, user, b"stuck")
    _uploaded_days_ago(client, document, 4 * 31)
    store = client.app.state.blob_store  # type: ignore[attr-defined]

    def fail(_name: str) -> None:
        raise ServiceRequestError("storage unavailable")

    monkeypatch.setattr(store, "delete_original", fail)
    assert _expire(client) == 0
    assert _exists(client, document)
