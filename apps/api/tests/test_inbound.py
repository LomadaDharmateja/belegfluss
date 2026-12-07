"""Invoices by email (M6a, ADR-0031): the organisation's address, and the route n8n calls.

Emails are simulated: the tests sign their posts exactly like Mailgun does (HMAC-SHA256 of timestamp
+ token with the webhook signing key), so no mail service is involved.
"""

import hashlib
import hmac
import io
import json
import logging
import re
import secrets
import time
import uuid
import zipfile
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from belegfluss import inbound
from belegfluss.models import (
    AuditEvent,
    Document,
    InboundAddress,
    InboundDelivery,
    InboundEmail,
)
from belegfluss.settings import Settings
from tests.conftest import REPO_ROOT, SignedInUser
from tests.test_account import CONFIRM as CONFIRM_DELETE

AUTOMATION_KEY = "test-automation-key-" + "x" * 24
SIGNING_KEY = "test-mailgun-signing-key"
DOMAIN = "in.example.test"
XRECHNUNG = (REPO_ROOT / "apps/web/public/samples/xrechnung.xml").read_bytes()
PDF = b"%PDF-1.7\n1 0 obj << /Type /Catalog >> endobj\ntrailer << /Root 1 0 R >>\n%%EOF\n"
PHOTO = b"\xff\xd8\xff\xe0" + b"\x00" * (40 * 1024)
LOGO = b"\x89PNG\r\n\x1a\n" + b"\x00" * 2000
AUTOMATION = {"Authorization": f"Bearer {AUTOMATION_KEY}"}


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(
        update={
            "automation_api_key": AUTOMATION_KEY,
            "mailgun_signing_key": SIGNING_KEY,
            "inbound_mail_domain": DOMAIN,
        }
    )


def _session(client: TestClient) -> Session:
    session: Session = client.app.state.session_factory()  # type: ignore[attr-defined]
    return session


def issue_address(client: TestClient, user: SignedInUser) -> str:
    response = client.post(f"/orgs/{user.org_id}/inbound/address", headers=user.headers)
    assert response.status_code == 201, response.text
    address: str = response.json()["address"]
    return address


def signed(
    timestamp: int | None = None, token: str | None = None, key: str = SIGNING_KEY
) -> dict[str, str]:
    """The three fields Mailgun adds to every post, signed the way its docs describe."""
    stamp = str(timestamp if timestamp is not None else int(time.time()))
    token = token or secrets.token_hex(25)
    signature = hmac.new(key.encode(), (stamp + token).encode(), hashlib.sha256).hexdigest()
    return {"timestamp": stamp, "token": token, "signature": signature}


def deliver(
    client: TestClient,
    recipient: str,
    *,
    file: tuple[str, bytes] | None = ("rechnung.xml", XRECHNUNG),
    message_id: str = "<invoice-1@supplier.example>",
    signature: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> Any:
    data = {"recipient": recipient, "message_id": message_id, **(signature or signed())}
    files = {"file": (file[0], file[1], "application/octet-stream")} if file else None
    return client.post(
        "/automation/inbound/documents",
        headers=AUTOMATION if headers is None else headers,
        data=data,
        files=files,
    )


# --- The address (Settings → Email inbox) --------------------------------------------------------


def test_the_inbox_is_off_until_an_owner_turns_it_on(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    response = client.get(f"/orgs/{user.org_id}/inbound", headers=user.headers)
    assert response.status_code == 200, response.text
    assert response.json() == {
        "available": True,
        "enabled": False,
        "created_at": None,
        "rotated_at": None,
        "recent": [],
    }


def test_the_address_is_shown_once_and_only_its_hash_is_stored(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    address = issue_address(client, user)
    assert re.fullmatch(r"[a-z2-7]{26}@in\.example\.test", address), address
    token = address.split("@")[0]

    status = client.get(f"/orgs/{user.org_id}/inbound", headers=user.headers).json()
    assert status["enabled"] is True
    assert token not in str(status)

    with _session(client) as session:
        row = session.get(InboundAddress, uuid.UUID(user.org_id))
        assert row is not None
        assert row.token_hash == hashlib.sha256(token.encode()).hexdigest()
        dump = session.execute(text("SELECT * FROM inbound_addresses")).all()
        assert token not in str(dump)
        actions = session.scalars(
            select(AuditEvent.action).where(AuditEvent.org_id == uuid.UUID(user.org_id))
        ).all()
    assert "inbound.address_issued" in actions


def test_a_new_address_replaces_the_old_one_at_once(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    old = issue_address(client, user)
    new = issue_address(client, user)
    assert new != old

    gone = deliver(client, old)
    assert gone.status_code == 404
    assert gone.json()["code"] == "inbound.unknown_address"
    assert deliver(client, new).status_code == 201
    with _session(client) as session:
        row = session.get(InboundAddress, uuid.UUID(user.org_id))
        assert row is not None and row.rotated_at is not None


def test_turning_the_inbox_off_stops_the_address(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    address = issue_address(client, user)
    response = client.delete(f"/orgs/{user.org_id}/inbound/address", headers=user.headers)
    assert response.status_code == 204, response.text

    assert deliver(client, address).status_code == 404
    status = client.get(f"/orgs/{user.org_id}/inbound", headers=user.headers).json()
    assert status["enabled"] is False


def test_without_a_mail_domain_the_inbox_is_unavailable(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    client.app.state.settings = client.app.state.settings.model_copy(  # type: ignore[attr-defined]
        update={"inbound_mail_domain": ""}
    )
    user = sign_in()
    assert (
        client.get(f"/orgs/{user.org_id}/inbound", headers=user.headers).json()["available"]
        is False
    )
    response = client.post(f"/orgs/{user.org_id}/inbound/address", headers=user.headers)
    assert response.status_code == 503
    assert response.json()["code"] == "inbound.unavailable"


def test_another_organisations_inbox_is_not_found(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    owner, stranger = sign_in(), sign_in()
    url = f"/orgs/{owner.org_id}/inbound"
    assert client.get(url, headers=stranger.headers).status_code == 404
    assert client.post(url + "/address", headers=stranger.headers).status_code == 404
    assert client.delete(url + "/address", headers=stranger.headers).status_code == 404


# --- The route n8n calls --------------------------------------------------------------------------


@pytest.mark.parametrize("given", [None, "Bearer wrong-key", f"Basic {AUTOMATION_KEY}"])
def test_the_automation_route_needs_the_key(
    client: TestClient, sign_in: Callable[[], SignedInUser], given: str | None
) -> None:
    address = issue_address(client, sign_in())
    response = deliver(client, address, headers={"Authorization": given} if given else {})
    assert response.status_code == 401
    assert response.json()["code"] == "auth.invalid_key"


@pytest.mark.parametrize("configured", ["", "unset"])
def test_a_missing_or_placeholder_key_means_no_access(
    client: TestClient, sign_in: Callable[[], SignedInUser], configured: str
) -> None:
    address = issue_address(client, sign_in())
    client.app.state.settings = client.app.state.settings.model_copy(  # type: ignore[attr-defined]
        update={"automation_api_key": configured, "mailgun_signing_key": configured}
    )
    given = {"Authorization": f"Bearer {configured}"}
    assert deliver(client, address, headers=given).status_code == 401

    # Even with the right automation key, a placeholder signing key signs nothing.
    client.app.state.settings = client.app.state.settings.model_copy(  # type: ignore[attr-defined]
        update={"automation_api_key": AUTOMATION_KEY}
    )
    forged = deliver(client, address, signature=signed(key=configured))
    assert forged.status_code == 403


@pytest.mark.parametrize(
    "signature",
    [
        signed(key="not-the-signing-key"),
        {**signed(), "token": "swapped-token"},
        signed(timestamp=int(time.time()) - 25 * 3600),  # older than the 8 h retry window allows
        signed(timestamp=int(time.time()) + 600),  # from the future
        {**signed(), "timestamp": "yesterday"},
    ],
)
def test_a_wrong_or_stale_signature_is_refused(
    client: TestClient, sign_in: Callable[[], SignedInUser], signature: dict[str, str]
) -> None:
    address = issue_address(client, sign_in())
    response = deliver(client, address, signature=signature)
    assert response.status_code == 403
    assert response.json()["code"] == "inbound.bad_signature"


def test_unknown_addresses_and_other_domains_are_not_found(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    address = issue_address(client, sign_in())
    token = address.split("@")[0]
    for recipient in [f"{'a' * 26}@{DOMAIN}", f"{token}@other.example", "no-at-sign"]:
        response = deliver(client, recipient)
        assert response.status_code == 404, recipient
        assert response.json()["code"] == "inbound.unknown_address"


def test_a_forwarded_xrechnung_becomes_a_document_from_email(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    address = issue_address(client, user)

    response = deliver(client, address.upper())  # mail servers may change the case
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["result"] == "accepted"

    documents = client.get(f"/orgs/{user.org_id}/documents", headers=user.headers).json()
    assert len(documents) == 1
    assert documents[0]["source"] == "email"
    assert documents[0]["id"] == body["document_id"]
    assert documents[0]["original_filename"] == "rechnung.xml"
    with _session(client) as session:
        document = session.get(Document, uuid.UUID(body["document_id"]))
        assert document is not None and document.uploaded_by is None
        event = session.scalars(
            select(AuditEvent).where(AuditEvent.action == "document.received_by_email")
        ).one()
        assert event.actor_user_id is None
        assert str(event.target_id) == body["document_id"]
    stored = client.app.state.blob_store.read(document.blob_name)  # type: ignore[attr-defined]
    assert stored == XRECHNUNG


def test_forwarding_the_same_email_again_creates_no_duplicate(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    address = issue_address(client, user)
    first_delivery = signed()
    assert deliver(client, address, signature=first_delivery).status_code == 201

    # Mailgun's retry with the original signature, and a second forward of the same email.
    retry = deliver(client, address, signature=first_delivery)
    second_forward = deliver(client, address, message_id="<fwd-2@user.example>")
    for response in (retry, second_forward):
        assert response.status_code == 200, response.text
        assert response.json()["result"] == "duplicate"
    documents = client.get(f"/orgs/{user.org_id}/documents", headers=user.headers).json()
    assert len(documents) == 1


def test_a_reused_signature_only_counts_for_its_own_email(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    """Mailgun's signature doesn't cover the body: a captured one must not carry other content."""
    victim, other = sign_in(), sign_in()
    address, other_address = issue_address(client, victim), issue_address(client, other)
    captured = signed()
    assert deliver(client, address, signature=captured).status_code == 201

    # A second attachment of the same email may use the same signature.
    same_email = deliver(client, address, signature=captured, file=("rechnung.pdf", PDF))
    assert same_email.status_code == 201
    for recipient, message_id in [
        (address, "<something-else@attacker.example>"),
        (other_address, "<invoice-1@supplier.example>"),
    ]:
        response = deliver(
            client, recipient, signature=captured, message_id=message_id, file=("x.pdf", PDF + b"x")
        )
        assert response.status_code == 403, recipient
        assert response.json()["code"] == "inbound.replay"


def test_an_email_without_attachments_is_recorded(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    address = issue_address(client, user)
    response = deliver(client, address, file=None)
    assert response.status_code == 200, response.text
    assert response.json() == {"result": "recorded", "reason": None, "document_id": None}
    recent = client.get(f"/orgs/{user.org_id}/inbound", headers=user.headers).json()["recent"]
    assert [(r["accepted"], r["duplicates"], r["rejected"]) for r in recent] == [(0, 0, 0)]


@pytest.mark.parametrize(
    ("file", "reason"),
    [
        (("notes.txt", b"just text, no invoice"), "upload.unsupported_type"),
        (("empty.pdf", b""), "upload.empty"),
        (("image001.png", LOGO), "inbound.image_too_small"),  # a logo from an email signature
    ],
)
def test_attachments_that_are_not_invoices_are_rejected_not_retried(
    client: TestClient,
    sign_in: Callable[[], SignedInUser],
    file: tuple[str, bytes],
    reason: str,
) -> None:
    user = sign_in()
    address = issue_address(client, user)
    response = deliver(client, address, file=file)
    assert response.status_code == 200, response.text  # not an error: nothing to retry
    assert response.json() == {"result": "rejected", "reason": reason, "document_id": None}
    assert client.get(f"/orgs/{user.org_id}/documents", headers=user.headers).json() == []
    recent = client.get(f"/orgs/{user.org_id}/inbound", headers=user.headers).json()["recent"]
    assert recent[0]["rejected"] == 1


def test_a_photo_of_a_receipt_is_accepted(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    address = issue_address(client, sign_in())
    assert deliver(client, address, file=("beleg.jpg", PHOTO)).status_code == 201


def test_caps_per_organisation_and_overall(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    client.app.state.settings = client.app.state.settings.model_copy(  # type: ignore[attr-defined]
        update={"inbound_daily_limit_per_org": 2, "inbound_daily_limit_total": 3}
    )
    first, second = sign_in(), sign_in()
    address, other = issue_address(client, first), issue_address(client, second)

    for n in range(2):
        assert deliver(client, address, file=(f"{n}.pdf", PDF + bytes([n]))).status_code == 201
    capped = deliver(client, address, file=("2.pdf", PDF + b"\x02"))
    assert capped.status_code == 429
    assert capped.json()["code"] == "inbound.limit_reached"
    # A duplicate isn't new work, so it still answers normally.
    assert deliver(client, address, file=("0.pdf", PDF + b"\x00")).status_code == 200

    assert deliver(client, other, file=("a.pdf", PDF + b"a")).status_code == 201
    assert deliver(client, other, file=("b.pdf", PDF + b"b")).status_code == 429  # 3 overall

    # Older than a day no longer counts.
    with _session(client) as session:
        session.execute(update(Document).values(created_at=datetime.now(UTC) - timedelta(hours=25)))
        session.commit()
    assert deliver(client, address, file=("2.pdf", PDF + b"\x02")).status_code == 201


def test_activity_shows_counts_only(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    address = issue_address(client, user)
    deliver(client, address)
    deliver(client, address, message_id="<two@x>", file=("notes.txt", b"plain text"))

    recent = client.get(f"/orgs/{user.org_id}/inbound", headers=user.headers).json()["recent"]
    assert len(recent) == 2
    assert set(recent[0]) == {"received_at", "accepted", "duplicates", "rejected"}
    assert (recent[1]["accepted"], recent[0]["rejected"]) == (1, 1)  # newest first


def test_nothing_identifying_is_logged_or_audited(
    client: TestClient,
    sign_in: Callable[[], SignedInUser],
    caplog: pytest.LogCaptureFixture,
) -> None:
    user = sign_in()
    address = issue_address(client, user)
    caplog.set_level(logging.DEBUG)
    deliver(client, address, file=("Rechnung-Mueller-4711.xml", XRECHNUNG))
    deliver(client, f"{'b' * 26}@{DOMAIN}")
    deliver(client, address, signature=signed(key="wrong"))

    local_part = address.split("@")[0]
    for private in (local_part, "Rechnung-Mueller-4711", "invoice-1@supplier.example", SIGNING_KEY):
        assert private not in caplog.text
    with _session(client) as session:
        rows = session.execute(text("SELECT * FROM audit_events")).all()
        rows += session.execute(text("SELECT * FROM inbound_emails")).all()
        rows += session.execute(text("SELECT * FROM inbound_deliveries")).all()
    for private in (local_part, "Rechnung-Mueller", "invoice-1@supplier.example"):
        assert private not in str(rows)


def test_old_rows_are_purged(client: TestClient, sign_in: Callable[[], SignedInUser]) -> None:
    """Replay protection after 2 days, email activity after 90 days (privacy policy, section 10)."""
    address = issue_address(client, sign_in())
    deliver(client, address)
    deliver(client, address, message_id="<two@x>")
    now = datetime.now(UTC)
    with _session(client) as session:
        session.execute(
            update(InboundDelivery)
            .where(InboundDelivery.message_id_hash == inbound.hash_text("<two@x>"))
            .values(seen_at=now - timedelta(days=3))
        )
        session.execute(
            update(InboundEmail)
            .where(InboundEmail.message_id_hash == inbound.hash_text("<two@x>"))
            .values(received_at=now - timedelta(days=91))
        )
        session.commit()
        assert inbound.purge_old(session, now) == 2
        session.commit()
        assert len(session.scalars(select(InboundDelivery)).all()) == 1
        assert len(session.scalars(select(InboundEmail)).all()) == 1


def test_the_account_export_holds_the_inbox_but_not_its_address(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    address = issue_address(client, user)
    deliver(client, address)
    response = client.get("/me/export", headers=user.headers)
    assert response.status_code == 200, response.text
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        data = json.loads(archive.read("data.json"))
    inbox = data["organizations"][0]["email_inbox"]
    assert inbox["enabled"] is True
    assert [(e["accepted"], e["duplicates"], e["rejected"]) for e in inbox["emails"]] == [(1, 0, 0)]
    assert address.split("@")[0] not in response.content.decode("latin-1")


def test_deleting_the_account_removes_the_inbox(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    address = issue_address(client, user)
    deliver(client, address)
    deleted = client.request("DELETE", "/me", headers=user.headers, json=CONFIRM_DELETE)
    assert deleted.status_code == 204, deleted.text
    with _session(client) as session:
        for table in ("inbound_addresses", "inbound_emails", "inbound_deliveries"):
            assert session.execute(text(f"SELECT count(*) FROM {table}")).scalar() == 0  # noqa: S608
