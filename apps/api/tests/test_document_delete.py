"""Deleting a single document (M5c, ADR-0028): the file first, then the rows, audited with IDs."""

import uuid
from collections.abc import Callable

import pytest
from azure.core.exceptions import ServiceRequestError
from fastapi.testclient import TestClient
from sqlalchemy import select

from belegfluss.models import AuditEvent, Document, FieldReview, Finding, Invoice
from belegfluss.pipeline import process_document
from belegfluss.settings import Settings
from belegfluss.storage import BlobStore
from tests.conftest import SignedInUser
from tests.test_account import count, read_document, services_of, session_of, store_of
from tests.test_pipeline import CII, upload


def delete(client: TestClient, user: SignedInUser, document_id: uuid.UUID, org_id: str = "") -> int:
    path = f"/orgs/{org_id or user.org_id}/documents/{document_id}"
    return client.delete(path, headers=user.headers).status_code


def original_of(client: TestClient, document_id: uuid.UUID) -> str:
    with session_of(client) as session:
        return str(session.get_one(Document, document_id).blob_name)


def test_deleting_a_document_removes_its_rows_and_its_file_only(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    document_id = read_document(client, user, "DELETE-ME")  # with invoice, finding and review
    kept = upload(client, user, "kept.xml", CII, "application/xml")
    store = store_of(client)
    gone_blob, kept_blob = original_of(client, document_id), original_of(client, kept)

    assert delete(client, user, document_id) == 204

    for model in (Document, Invoice, Finding, FieldReview):
        column = "id" if model is Document else "document_id"
        assert count(client, model, **{column: document_id}) == 0, model.__name__
    assert gone_blob not in store.blob_names(BlobStore.org_prefix(uuid.UUID(user.org_id)))
    path = f"/orgs/{user.org_id}/documents/{document_id}"
    assert client.get(path, headers=user.headers).status_code == 404

    # The other document of the same organisation is untouched.
    assert count(client, Document, id=kept) == 1
    assert kept_blob in store.blob_names(BlobStore.org_prefix(uuid.UUID(user.org_id)))


def test_deleting_a_document_is_audited_with_ids_only(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    document_id = upload(client, user, "audited.xml", CII, "application/xml")

    delete(client, user, document_id)

    with session_of(client) as session:
        [event] = session.scalars(
            select(AuditEvent).where(AuditEvent.action == "document.deleted")
        ).all()
        assert event.target_id == document_id
        assert event.org_id == uuid.UUID(user.org_id)
        assert event.actor_user_id == uuid.UUID(user.user_id)


def test_an_approved_document_can_be_deleted(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    document_id = upload(client, user, "approved.xml", CII, "application/xml")
    with session_of(client) as session, session.begin():
        session.get_one(Document, document_id).status = "approved"

    assert delete(client, user, document_id) == 204
    assert count(client, Document, id=document_id) == 0


def test_another_organisations_document_cant_be_deleted(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    alice, bob = sign_in(), sign_in()
    document_id = upload(client, alice, "alice.xml", CII, "application/xml")

    assert delete(client, bob, document_id) == 404  # through Bob's organisation: not there
    # Through Alice's organisation: Bob isn't a member, and non-members get 404 (tenancy.py).
    assert delete(client, bob, document_id, org_id=alice.org_id) == 404
    assert count(client, Document, id=document_id) == 1


def test_the_same_file_can_be_uploaded_again_after_deletion(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    first = upload(client, user, "again.xml", CII, "application/xml")
    delete(client, user, first)

    second = upload(client, user, "again.xml", CII, "application/xml")  # 201, not a duplicate

    assert second != first
    assert original_of(client, second) in store_of(client).blob_names(
        BlobStore.org_prefix(uuid.UUID(user.org_id))
    )


def test_a_queued_job_for_a_deleted_document_ends_quietly(
    client: TestClient, settings: Settings, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    document_id = upload(client, user, "late.xml", CII, "application/xml")
    delete(client, user, document_id)

    assert process_document(document_id, services_of(client, settings)) is False


def test_if_the_file_cant_be_deleted_nothing_is_deleted(
    client: TestClient, sign_in: Callable[[], SignedInUser], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The file goes first: a failure leaves the document as it was, and the user can retry.
    The other order could leave an original behind for good (the sweep only removes folders of
    deleted organisations)."""
    user = sign_in()
    document_id = upload(client, user, "retry.xml", CII, "application/xml")
    store = store_of(client)

    def unreachable(name: str) -> None:
        raise ServiceRequestError("storage unreachable")

    monkeypatch.setattr(store, "delete_original", unreachable)
    response = client.delete(f"/orgs/{user.org_id}/documents/{document_id}", headers=user.headers)
    assert response.status_code == 503
    assert response.json()["code"] == "document.delete_failed"
    assert count(client, Document, id=document_id) == 1

    monkeypatch.undo()
    assert delete(client, user, document_id) == 204
