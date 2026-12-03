"""A user's own data (M5b, ADR-0027): terms gate, research consent, export and deletion."""

import io
import json
import uuid
import zipfile
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from belegfluss.legal import TERMS_VERSION
from belegfluss.models import (
    AuditEvent,
    Document,
    FieldReview,
    Finding,
    Invoice,
    Membership,
    Organization,
    SigninDeletion,
    User,
)
from belegfluss.pipeline import Services, process_document
from belegfluss.queue import DocumentQueue
from belegfluss.reading import Syntax, read_invoice
from belegfluss.settings import Settings
from belegfluss.storage import BlobStore
from belegfluss.validation import ValidatorClient
from belegfluss.worker import MAX_ORPHAN_ORGS_PER_SWEEP, Worker
from tests.conftest import TENANT_ID, SignedInUser, bearer, make_token
from tests.pdfs import text_pdf
from tests.test_pipeline import CII, upload

CONFIRM = {"confirm": "DELETE"}


def session_of(client: TestClient) -> Any:
    return client.app.state.session_factory()  # type: ignore[attr-defined]


def store_of(client: TestClient) -> BlobStore:
    return client.app.state.blob_store  # type: ignore[attr-defined,no-any-return]


@pytest.fixture
def new_user(client: TestClient, signing_key: Any) -> Callable[[], tuple[dict[str, str], str]]:
    """A user who has signed in but not accepted the terms yet. Returns headers and the oid."""

    def _new_user() -> tuple[dict[str, str], str]:
        oid = str(uuid.uuid4())
        headers = bearer(make_token(signing_key, oid=oid))
        assert client.get("/me", headers=headers).status_code == 200
        return headers, oid

    return _new_user


def read_document(client: TestClient, user: SignedInUser, marker: str) -> uuid.UUID:
    """Upload a PDF and store an invoice, a finding and a review for it, as the worker and a
    review would."""
    document_id = upload(
        client, user, f"{marker}.pdf", text_pdf([f"Rechnung {marker}"]), "application/pdf"
    )
    model = read_invoice(CII, Syntax.CII)
    with session_of(client) as session, session.begin():
        document = session.get(Document, document_id)
        document.status = "needs_review"
        session.add(
            Invoice(
                document_id=document_id,
                org_id=document.org_id,
                source="ai",
                number=marker,
                seller_name=model.seller.name,
                model=model.model_dump(mode="json"),
                pipeline_version="test",
            )
        )
        session.add(
            Finding(
                document_id=document_id,
                org_id=document.org_id,
                origin="belegfluss",
                code="BF-TEST",
                severity="warning",
            )
        )
        session.add(
            FieldReview(
                document_id=document_id,
                org_id=document.org_id,
                field="number",
                before="old",
                after=marker,
            )
        )
    return document_id


def count(client: TestClient, model: Any, **where: object) -> int:
    with session_of(client) as session:
        query = select(func.count()).select_from(model)
        for column, value in where.items():
            query = query.where(getattr(model, column) == value)
        return int(session.scalar(query))


# --- Terms gate -------------------------------------------------------------------------------


def test_me_reports_terms_and_consent(
    client: TestClient, new_user: Callable[[], tuple[dict[str, str], str]]
) -> None:
    headers, _ = new_user()
    body = client.get("/me", headers=headers).json()
    assert body["terms_version"] == TERMS_VERSION
    assert body["terms_accepted"] is False
    assert body["research_consent"] is False


def test_organisation_routes_need_the_current_terms(
    client: TestClient, new_user: Callable[[], tuple[dict[str, str], str]]
) -> None:
    headers, _ = new_user()
    org_id = client.get("/me", headers=headers).json()["organizations"][0]["id"]

    refused = client.get(f"/orgs/{org_id}/documents", headers=headers)
    assert refused.status_code == 403
    assert refused.json()["code"] == "terms.required"

    accepted = client.post("/me/terms", headers=headers, json={"version": TERMS_VERSION})
    assert accepted.status_code == 204
    assert client.get("/me", headers=headers).json()["terms_accepted"] is True
    assert client.get(f"/orgs/{org_id}/documents", headers=headers).status_code == 200


def test_accepting_another_version_than_the_current_one_is_refused(
    client: TestClient, new_user: Callable[[], tuple[dict[str, str], str]]
) -> None:
    headers, _ = new_user()
    response = client.post("/me/terms", headers=headers, json={"version": "2000-01-01"})
    assert response.status_code == 409
    assert response.json()["code"] == "terms.outdated"
    assert client.get("/me", headers=headers).json()["terms_accepted"] is False


def test_accepting_the_terms_is_audited(client: TestClient, sign_in: Callable[[], Any]) -> None:
    user = sign_in()  # accepts the terms
    with session_of(client) as session:
        actions = set(
            session.scalars(
                select(AuditEvent.action).where(AuditEvent.actor_user_id == uuid.UUID(user.user_id))
            )
        )
    assert "terms.accepted" in actions


# --- Research consent -------------------------------------------------------------------------


def test_research_consent_can_be_given_and_withdrawn(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    given = client.put(
        "/me/research-consent",
        headers=user.headers,
        json={"granted": True, "version": TERMS_VERSION},
    )
    assert given.status_code == 204
    assert client.get("/me", headers=user.headers).json()["research_consent"] is True
    with session_of(client) as session:
        row = session.get(User, uuid.UUID(user.user_id))
        assert row.research_consent_version == TERMS_VERSION
        assert row.research_consent_at is not None

    withdrawn = client.put(
        "/me/research-consent",
        headers=user.headers,
        json={"granted": False, "version": TERMS_VERSION},
    )
    assert withdrawn.status_code == 204
    assert client.get("/me", headers=user.headers).json()["research_consent"] is False
    with session_of(client) as session:
        actions = list(
            session.scalars(
                select(AuditEvent.action)
                .where(AuditEvent.actor_user_id == uuid.UUID(user.user_id))
                .where(AuditEvent.action.like("consent.%"))
                .order_by(AuditEvent.at)
            )
        )
    assert actions == ["consent.research.granted", "consent.research.withdrawn"]


def test_research_consent_for_an_old_text_is_refused(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    response = client.put(
        "/me/research-consent",
        headers=user.headers,
        json={"granted": True, "version": "2000-01-01"},
    )
    assert response.status_code == 409
    assert client.get("/me", headers=user.headers).json()["research_consent"] is False


# --- Export -----------------------------------------------------------------------------------


def exported(client: TestClient, headers: dict[str, str]) -> zipfile.ZipFile:
    response = client.get("/me/export", headers=headers)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    return zipfile.ZipFile(io.BytesIO(response.content))


def test_export_holds_every_document_and_all_data_about_it(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    read_id = read_document(client, user, "INV-EXPORT-1")
    xml_id = upload(client, user, "plain.xml", CII, "application/xml")  # still "received"

    archive = exported(client, user.headers)
    data = json.loads(archive.read("data.json"))

    assert data["user"]["id"] == user.user_id
    assert data["user"]["sign_in"]["tenant_id"] == TENANT_ID
    assert data["user"]["terms_version"] == TERMS_VERSION
    [org] = data["organizations"]
    assert org["id"] == user.org_id
    assert org["role"] == "owner"
    documents = {doc["id"]: doc for doc in org["documents"]}
    assert set(documents) == {str(read_id), str(xml_id)}

    read = documents[str(read_id)]
    assert read["original_filename"] == "INV-EXPORT-1.pdf"
    assert read["invoice"]["number"] == "INV-EXPORT-1"
    assert read["invoice"]["model"]["number"]  # the full model, not only the summary
    assert [f["code"] for f in read["findings"]] == ["BF-TEST"]
    assert [(r["field"], r["after"]) for r in read["reviews"]] == [("number", "INV-EXPORT-1")]
    assert "document.uploaded" in {event["action"] for event in org["audit_events"]}

    # Every original is in the ZIP, byte-identical, where data.json says it is.
    assert archive.read(documents[str(xml_id)]["file"]) == CII
    assert documents[str(xml_id)]["invoice"] is None
    assert {"LIESMICH.txt", "README.txt"} <= set(archive.namelist())


def test_export_holds_nothing_of_other_users(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    alice, bob = sign_in(), sign_in()
    read_document(client, alice, "ALICE-ONLY")
    upload(client, bob, "bob.xml", CII, "application/xml")

    archive = exported(client, bob.headers)
    everything = b"".join(archive.read(name) for name in archive.namelist())
    assert b"ALICE-ONLY" not in everything
    assert alice.org_id.encode() not in everything
    assert alice.user_id.encode() not in everything


def test_export_works_before_accepting_new_terms(
    client: TestClient, new_user: Callable[[], tuple[dict[str, str], str]]
) -> None:
    """Someone who doesn't accept changed terms can still leave with their data."""
    headers, _ = new_user()
    data = json.loads(exported(client, headers).read("data.json"))
    assert data["user"]["terms_version"] is None


def test_export_is_audited(client: TestClient, sign_in: Callable[[], SignedInUser]) -> None:
    user = sign_in()
    exported(client, user.headers)
    assert (
        count(client, AuditEvent, action="account.exported", actor_user_id=uuid.UUID(user.user_id))
        == 1
    )


# --- Deletion ---------------------------------------------------------------------------------


def test_deleting_the_account_removes_all_rows_and_files(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    alice, bob = sign_in(), sign_in()
    read_document(client, alice, "ALICE-DELETE")
    upload(client, alice, "alice.xml", CII, "application/xml")
    bobs_document = upload(client, bob, "bob.xml", CII, "application/xml")
    store = store_of(client)
    alice_org, alice_id = uuid.UUID(alice.org_id), uuid.UUID(alice.user_id)
    assert store.blob_names(BlobStore.org_prefix(alice_org))

    response = client.request("DELETE", "/me", headers=alice.headers, json=CONFIRM)
    assert response.status_code == 204

    assert count(client, User, id=alice_id) == 0
    assert count(client, Organization, id=alice_org) == 0
    assert count(client, Membership, user_id=alice_id) == 0
    for model in (Document, Invoice, Finding, FieldReview, AuditEvent):
        assert count(client, model, org_id=alice_org) == 0, model.__name__
    assert store.blob_names(BlobStore.org_prefix(alice_org)) == []

    # Bob is untouched.
    assert count(client, Document, id=bobs_document) == 1
    assert store.blob_names(BlobStore.org_prefix(uuid.UUID(bob.org_id)))


def test_deleting_the_account_leaves_a_request_for_the_sign_in_account_and_an_audit_event(
    client: TestClient, new_user: Callable[[], tuple[dict[str, str], str]]
) -> None:
    headers, oid = new_user()
    user_id = client.get("/me", headers=headers).json()["user_id"]

    assert client.request("DELETE", "/me", headers=headers, json=CONFIRM).status_code == 204

    with session_of(client) as session:
        [request] = session.scalars(select(SigninDeletion)).all()
        assert (request.idp_tenant_id, request.idp_object_id) == (TENANT_ID, oid)
        [event] = session.scalars(
            select(AuditEvent).where(AuditEvent.action == "user.deleted")
        ).all()
        assert event.target_id == uuid.UUID(user_id)
        assert event.org_id is None
        assert event.actor_user_id is None  # the user row is gone


@pytest.mark.parametrize("body", [None, {}, {"confirm": "yes"}])
def test_deleting_needs_the_confirmation_word(
    client: TestClient, sign_in: Callable[[], SignedInUser], body: dict[str, str] | None
) -> None:
    user = sign_in()
    response = client.request("DELETE", "/me", headers=user.headers, json=body)
    assert response.status_code == 422
    assert count(client, User, id=uuid.UUID(user.user_id)) == 1


def test_signing_in_again_after_deletion_starts_with_an_empty_account(
    client: TestClient, signing_key: Any, new_user: Callable[[], tuple[dict[str, str], str]]
) -> None:
    headers, oid = new_user()
    before = client.get("/me", headers=headers).json()
    client.request("DELETE", "/me", headers=headers, json=CONFIRM)

    after = client.get("/me", headers=bearer(make_token(signing_key, oid=oid))).json()
    assert after["user_id"] != before["user_id"]
    assert after["organizations"][0]["id"] != before["organizations"][0]["id"]
    assert after["terms_accepted"] is False


def test_a_queued_job_for_a_deleted_document_ends_quietly(
    client: TestClient, settings: Settings, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    document_id = upload(client, user, "late.xml", CII, "application/xml")
    client.request("DELETE", "/me", headers=user.headers, json=CONFIRM)

    services = services_of(client, settings)
    assert process_document(document_id, services) is False


# --- Sweep: blob folders of deleted organisations ----------------------------------------------


def services_of(client: TestClient, settings: Settings) -> Services:
    state = client.app.state  # type: ignore[attr-defined]
    return Services(
        session_factory=state.session_factory,
        blob_store=state.blob_store,
        validator=ValidatorClient("http://127.0.0.1:9"),  # never called here
        validator_config=settings.validator_config,
        max_pdf_pages=settings.max_pdf_pages,
    )


def put_blob(store: BlobStore, org_id: uuid.UUID) -> None:
    store.put_original(org_id, uuid.uuid4().hex, io.BytesIO(b"x"), "application/xml")


def test_the_sweep_removes_files_of_deleted_organisations_only(
    client: TestClient, settings: Settings, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    kept = upload(client, user, "kept.xml", CII, "application/xml")
    store = store_of(client)
    orphan = uuid.uuid4()  # e.g. an upload that raced the deletion, or a failed blob deletion
    put_blob(store, orphan)

    worker = Worker(services_of(client, settings), DocumentQueue.from_settings(settings))
    assert worker.remove_orphan_blobs() == 1

    assert store.blob_names(BlobStore.org_prefix(orphan)) == []
    assert count(client, Document, id=kept) == 1
    assert store.blob_names(BlobStore.org_prefix(uuid.UUID(user.org_id)))


def test_the_sweep_removes_at_most_a_few_folders_per_run(
    client: TestClient, settings: Settings
) -> None:
    """A guard against a bug that sees every organisation as deleted: blob soft delete keeps
    removed files 7 days, and the cap keeps one run from removing everything."""
    store = store_of(client)
    for _ in range(MAX_ORPHAN_ORGS_PER_SWEEP + 2):
        put_blob(store, uuid.uuid4())

    worker = Worker(services_of(client, settings), DocumentQueue.from_settings(settings))
    assert worker.remove_orphan_blobs() == MAX_ORPHAN_ORGS_PER_SWEEP
    assert worker.remove_orphan_blobs() == 2
    assert worker.remove_orphan_blobs() == 0
