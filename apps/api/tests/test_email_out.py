"""Email out (M6b, ADR-0032): a member's daily note and the accountant's monthly download link.

No email leaves the tests: a FakeSender records what would be sent. Links carry their token in the
URL fragment (#...), which browsers never send to a server; the public routes take it in the body.
"""

import io
import logging
import re
import uuid
import zipfile
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from belegfluss import mail, notify, sweep
from belegfluss.mail import Email
from belegfluss.models import AuditEvent, Document, EmailRecipient, ExportLink
from belegfluss.settings import Settings
from belegfluss.worker import Worker
from tests.conftest import SignedInUser
from tests.test_account import CONFIRM as CONFIRM_DELETE
from tests.test_review_export import ai_document, path
from tests.test_review_export import worker as worker

BERLIN = notify.BERLIN
ME = "member@example.test"
ACCOUNTANT = "kanzlei@example.test"


class FakeSender:
    """Records emails instead of sending them; `fail` makes every send raise."""

    def __init__(self) -> None:
        self.sent: list[Email] = []
        self.fail = False

    def send(self, email: Email) -> None:
        if self.fail:
            raise mail.SendError("test: sending failed")
        self.sent.append(email)


@pytest.fixture
def fake(client: TestClient) -> FakeSender:
    sender = FakeSender()
    client.app.state.email_sender = sender  # type: ignore[attr-defined]
    return sender


@pytest.fixture
def user(sign_in: Callable[[], SignedInUser]) -> SignedInUser:
    return sign_in()


def token_in(email: Email, page: str) -> str:
    """The token of a link like https://web/<page>#<token> in the email's text."""
    match = re.search(rf"/{re.escape(page)}#([A-Za-z0-9_-]+)", email.text)
    assert match, f"no /{page}# link in: {email.text}"
    assert match.group(1) in email.html
    return match.group(1)


def request(client: TestClient, user: SignedInUser, kind: str, address: str) -> object:
    return client.put(
        f"/orgs/{user.org_id}/email/{kind}",
        headers=user.headers,
        json={"address": address, "language": "de"},
    )


def confirm(
    client: TestClient, fake: FakeSender, user: SignedInUser, kind: str, address: str
) -> None:
    response = request(client, user, kind, address)
    assert response.status_code == 202, response.text  # type: ignore[attr-defined]
    token = token_in(fake.sent[-1], "email/confirm")
    assert client.post("/public/email/confirm", json={"token": token}).status_code == 204


def status(client: TestClient, user: SignedInUser) -> dict[str, object]:
    response = client.get(f"/orgs/{user.org_id}/email", headers=user.headers)
    assert response.status_code == 200, response.text
    body: dict[str, object] = response.json()
    return body


def run(client: TestClient, sender: FakeSender, now: datetime) -> None:
    notify.run_due(
        client.app.state.session_factory,  # type: ignore[attr-defined]
        sender,
        client.app.state.settings,  # type: ignore[attr-defined]
        now,
    )


def needs_check(
    client: TestClient, user: SignedInUser, at: datetime, status: str = "needs_review"
) -> None:
    """A document of the user's organisation that entered `status` at `at`."""
    with client.app.state.session_factory.begin() as session:  # type: ignore[attr-defined]
        session.add(
            Document(
                org_id=uuid.UUID(user.org_id),
                sha256=uuid.uuid4().hex * 2,
                media_type="application/pdf",
                size_bytes=10,
                original_filename="scan.pdf",
                blob_name=f"test/{uuid.uuid4()}",
                status=status,
                status_changed_at=at,
            )
        )


def previous_month(today: date) -> date:
    return (today.replace(day=1) - timedelta(days=1)).replace(day=1)


# --- Switched off ---------------------------------------------------------------------------------


def test_without_a_sender_email_out_is_unavailable(client: TestClient, user: SignedInUser) -> None:
    assert status(client, user)["available"] is False
    response = request(client, user, "notes", ME)
    assert response.status_code == 503  # type: ignore[attr-defined]
    assert response.json()["code"] == "email.unavailable"  # type: ignore[attr-defined]


# --- Double opt-in --------------------------------------------------------------------------------


def test_an_address_starts_pending_and_is_confirmed_by_its_link(
    client: TestClient, user: SignedInUser, fake: FakeSender
) -> None:
    response = request(client, user, "notes", ME)
    assert response.status_code == 202  # type: ignore[attr-defined]
    (email,) = fake.sent
    assert email.to == ME
    assert "bestätigen" in email.subject
    notes = status(client, user)["notes"]
    assert isinstance(notes, dict)
    assert (notes["address"], notes["confirmed"]) == (ME, False)

    token = token_in(email, "email/confirm")
    assert client.post("/public/email/confirm", json={"token": token}).status_code == 204
    notes = status(client, user)["notes"]
    assert isinstance(notes, dict) and notes["confirmed"] is True
    # A used link doesn't work twice.
    again = client.post("/public/email/confirm", json={"token": token})
    assert (again.status_code, again.json()["code"]) == (404, "email.invalid_link")


def test_a_confirmation_link_expires_after_seven_days(
    client: TestClient, user: SignedInUser, fake: FakeSender
) -> None:
    request(client, user, "accountant", ACCOUNTANT)
    token = token_in(fake.sent[-1], "email/confirm")
    with client.app.state.session_factory.begin() as session:  # type: ignore[attr-defined]
        session.execute(
            update(EmailRecipient).values(confirm_sent_at=datetime.now(UTC) - timedelta(days=8))
        )
    assert client.post("/public/email/confirm", json={"token": token}).status_code == 404


def test_a_new_address_needs_a_new_confirmation(
    client: TestClient, user: SignedInUser, fake: FakeSender
) -> None:
    confirm(client, fake, user, "accountant", ACCOUNTANT)
    request(client, user, "accountant", "neue-kanzlei@example.test")
    accountant = status(client, user)["accountant"]
    assert isinstance(accountant, dict)
    assert (accountant["address"], accountant["confirmed"]) == ("neue-kanzlei@example.test", False)


def test_confirmation_emails_are_capped_per_organisation(
    client: TestClient, user: SignedInUser, fake: FakeSender
) -> None:
    for n in range(3):
        assert request(client, user, "notes", f"a{n}@example.test").status_code == 202  # type: ignore[attr-defined]
    fourth = request(client, user, "notes", "a4@example.test")
    assert (fourth.status_code, fourth.json()["code"]) == (429, "email.limit_reached")  # type: ignore[attr-defined]
    assert len(fake.sent) == 3


def test_a_failed_send_is_reported_and_can_be_retried(
    client: TestClient, user: SignedInUser, fake: FakeSender
) -> None:
    fake.fail = True
    failed = request(client, user, "notes", ME)
    assert (failed.status_code, failed.json()["code"]) == (502, "email.send_failed")  # type: ignore[attr-defined]
    fake.fail = False
    assert request(client, user, "notes", ME).status_code == 202  # type: ignore[attr-defined]


def test_invalid_addresses_are_refused(
    client: TestClient, user: SignedInUser, fake: FakeSender
) -> None:
    for address in ("not-an-address", "a@b", "two@@example.test", "x" * 250 + "@example.test"):
        assert request(client, user, "notes", address).status_code == 422  # type: ignore[attr-defined]
    assert fake.sent == []


def test_another_organisations_settings_are_not_found(
    client: TestClient, sign_in: Callable[[], SignedInUser], fake: FakeSender
) -> None:
    owner, stranger = sign_in(), sign_in()
    response = client.get(f"/orgs/{owner.org_id}/email", headers=stranger.headers)
    assert response.status_code == 404
    response = client.put(
        f"/orgs/{owner.org_id}/email/accountant",
        headers=stranger.headers,
        json={"address": ACCOUNTANT, "language": "de"},
    )
    assert response.status_code == 404


# --- The daily note -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("before", "after"),
    [
        # Winter (CET, UTC+1): 07:00 in Berlin is 06:00 UTC.
        (datetime(2027, 1, 12, 5, 59, tzinfo=UTC), datetime(2027, 1, 12, 6, 0, tzinfo=UTC)),
        # Summer (CEST, UTC+2): 07:00 in Berlin is 05:00 UTC.
        (datetime(2027, 7, 12, 4, 59, tzinfo=UTC), datetime(2027, 7, 12, 5, 0, tzinfo=UTC)),
    ],
)
def test_the_note_goes_out_from_seven_in_berlin_and_once_a_day(
    client: TestClient, user: SignedInUser, fake: FakeSender, before: datetime, after: datetime
) -> None:
    confirm(client, fake, user, "notes", ME)
    with client.app.state.session_factory.begin() as session:  # type: ignore[attr-defined]
        session.execute(update(EmailRecipient).values(confirmed_at=before - timedelta(days=1)))
    needs_check(client, user, before - timedelta(hours=10))
    fake.sent.clear()

    run(client, fake, before)
    assert fake.sent == []
    run(client, fake, after)
    (note,) = fake.sent
    assert note.to == ME
    assert "1" in note.subject
    assert "/#" not in note.text  # the note links to the app, it carries no token for it
    needs_check(client, user, after + timedelta(hours=2))
    run(client, fake, after + timedelta(hours=3))
    assert len(fake.sent) == 1  # once a day
    run(client, fake, after + timedelta(days=1))
    assert len(fake.sent) == 2  # the next morning, for the document that came later


def test_the_note_only_counts_documents_that_newly_need_a_check(
    client: TestClient, user: SignedInUser, fake: FakeSender
) -> None:
    now = datetime(2027, 3, 3, 9, 0, tzinfo=BERLIN)
    confirm(client, fake, user, "notes", ME)
    with client.app.state.session_factory.begin() as session:  # type: ignore[attr-defined]
        session.execute(update(EmailRecipient).values(confirmed_at=now - timedelta(days=2)))
    needs_check(client, user, now - timedelta(days=3))  # from before the confirmation: not new
    needs_check(client, user, now - timedelta(hours=5), status="ready")  # nothing to check
    fake.sent.clear()
    run(client, fake, now)
    assert fake.sent == []

    needs_check(client, user, now - timedelta(hours=4))
    needs_check(client, user, now - timedelta(hours=3), status="failed")
    run(client, fake, now)
    (note,) = fake.sent
    assert "2" in note.subject  # two new ones
    assert "Insgesamt warten 3 Belege" in note.text  # three open in total


def test_no_note_before_confirmation(
    client: TestClient, user: SignedInUser, fake: FakeSender
) -> None:
    now = datetime(2027, 3, 3, 9, 0, tzinfo=BERLIN)
    request(client, user, "notes", ME)
    needs_check(client, user, now - timedelta(hours=1))
    fake.sent.clear()
    run(client, fake, now)
    assert fake.sent == []


# --- The accountant's monthly link ----------------------------------------------------------------


def approved_last_month(
    client: TestClient, worker: Worker, user: SignedInUser, today: date
) -> uuid.UUID:
    issued = previous_month(today) + timedelta(days=10)
    document_id = ai_document(client, worker, user, issue_date=issued)
    response = client.post(path(user, document_id, "/approve"), headers=user.headers, json={})
    assert response.status_code == 200, response.text
    return document_id


def accountant_with_link(
    client: TestClient, fake: FakeSender, worker: Worker, user: SignedInUser
) -> str:
    """A confirmed accountant and last month's link, sent now; returns the link's token."""
    now = datetime.now(BERLIN).replace(hour=8)
    approved_last_month(client, worker, user, now.date())
    confirm(client, fake, user, "accountant", ACCOUNTANT)
    fake.sent.clear()
    run(client, fake, now)
    (email,) = fake.sent
    assert email.to == ACCOUNTANT
    return token_in(email, "download")


def test_the_accountant_gets_last_months_link_once(
    client: TestClient, user: SignedInUser, fake: FakeSender, worker: Worker
) -> None:
    accountant_with_link(client, fake, worker, user)
    run(client, fake, datetime.now(BERLIN).replace(hour=9))
    assert len(fake.sent) == 1
    with client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        (link,) = session.scalars(select(ExportLink)).all()
        assert link.period_start == previous_month(datetime.now(BERLIN).date())
        assert link.emailed_at is not None
        assert link.expires_at - link.created_at == timedelta(days=14)
    last_link = status(client, user)["last_link"]
    assert isinstance(last_link, dict) and last_link["downloads"] == 0


def test_no_link_for_a_month_without_approved_documents(
    client: TestClient, user: SignedInUser, fake: FakeSender
) -> None:
    confirm(client, fake, user, "accountant", ACCOUNTANT)
    fake.sent.clear()
    run(client, fake, datetime.now(BERLIN).replace(hour=8))
    assert fake.sent == []


def test_a_link_that_fails_to_send_is_retried_at_most_three_times(
    client: TestClient, user: SignedInUser, fake: FakeSender, worker: Worker
) -> None:
    now = datetime.now(BERLIN).replace(hour=8)
    approved_last_month(client, worker, user, now.date())
    confirm(client, fake, user, "accountant", ACCOUNTANT)
    fake.fail = True
    for minutes in range(0, 60, 15):
        run(client, fake, now + timedelta(minutes=minutes))
    with client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        (link,) = session.scalars(select(ExportLink)).all()
        assert (link.attempts, link.emailed_at) == (3, None)


def test_the_link_downloads_what_the_settings_export_gives_for_that_month(
    client: TestClient, user: SignedInUser, fake: FakeSender, worker: Worker
) -> None:
    token = accountant_with_link(client, fake, worker, user)
    info = client.post("/public/exports/info", json={"token": token})
    assert info.status_code == 200, info.text
    body = info.json()
    period_start = date.fromisoformat(body["period_start"])
    assert body["documents"] == 1
    assert body["organization"]

    download = client.post("/public/exports/download", json={"token": token})
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/zip"
    period_end = date.fromisoformat(body["period_end"])
    own = client.get(
        f"/orgs/{user.org_id}/export?from={period_start}&to={period_end}", headers=user.headers
    )
    by_link, by_settings = (
        zipfile.ZipFile(io.BytesIO(download.content)),
        zipfile.ZipFile(io.BytesIO(own.content)),
    )
    assert sorted(by_link.namelist()) == sorted(by_settings.namelist())
    for name in by_link.namelist():
        assert by_link.read(name) == by_settings.read(name)
    last_link = status(client, user)["last_link"]
    assert isinstance(last_link, dict) and last_link["downloads"] == 1


def test_expired_revoked_and_unknown_links_all_answer_404(
    client: TestClient, user: SignedInUser, fake: FakeSender, worker: Worker
) -> None:
    token = accountant_with_link(client, fake, worker, user)
    assert client.post("/public/exports/info", json={"token": "x" * 26}).status_code == 404
    with client.app.state.session_factory.begin() as session:  # type: ignore[attr-defined]
        session.execute(
            update(ExportLink).values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
        )
    assert client.post("/public/exports/download", json={"token": token}).status_code == 404

    with client.app.state.session_factory.begin() as session:  # type: ignore[attr-defined]
        session.execute(update(ExportLink).values(expires_at=datetime.now(UTC) + timedelta(days=1)))
    assert client.post("/public/exports/info", json={"token": token}).status_code == 200
    # Turning the accountant off ends the link at once.
    off = client.delete(f"/orgs/{user.org_id}/email/accountant", headers=user.headers)
    assert off.status_code == 204
    response = client.post("/public/exports/download", json={"token": token})
    assert (response.status_code, response.json()["code"]) == (404, "export.invalid_link")


# --- Stopping -------------------------------------------------------------------------------------


def test_the_stop_link_in_a_note_works_without_signing_in(
    client: TestClient, user: SignedInUser, fake: FakeSender
) -> None:
    now = datetime(2027, 3, 3, 9, 0, tzinfo=BERLIN)
    confirm(client, fake, user, "notes", ME)
    with client.app.state.session_factory.begin() as session:  # type: ignore[attr-defined]
        session.execute(update(EmailRecipient).values(confirmed_at=now - timedelta(days=1)))
    needs_check(client, user, now - timedelta(hours=1))
    run(client, fake, now)
    stop = token_in(fake.sent[-1], "email/stop")
    assert client.post("/public/email/stop", json={"token": stop}).status_code == 204
    assert status(client, user)["notes"] is None

    needs_check(client, user, now + timedelta(hours=20))
    fake.sent.clear()
    run(client, fake, now + timedelta(days=1))
    assert fake.sent == []
    assert client.post("/public/email/stop", json={"token": stop}).status_code == 404


def test_a_stop_link_ends_only_its_own_kind_of_email(
    client: TestClient, user: SignedInUser, fake: FakeSender, worker: Worker
) -> None:
    # One address for both (seen on dev, 2026-12-07): the notes' stop link must not end the
    # accountant's links, and the stop page says only "these emails" (LinkAction.test.tsx).
    download = accountant_with_link(client, fake, worker, user)
    confirm(client, fake, user, "notes", ACCOUNTANT)
    with client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        notes = session.scalar(select(EmailRecipient).where(EmailRecipient.kind == "notes"))
        assert notes is not None
        stop = notes.stop_token

    assert client.post("/public/email/stop", json={"token": stop}).status_code == 204
    assert status(client, user)["notes"] is None
    assert status(client, user)["accountant"] is not None
    assert client.post("/public/exports/info", json={"token": download}).status_code == 200


def test_the_accountants_stop_link_also_ends_the_open_link(
    client: TestClient, user: SignedInUser, fake: FakeSender, worker: Worker
) -> None:
    download = accountant_with_link(client, fake, worker, user)
    stop = token_in(fake.sent[-1], "email/stop")

    assert client.post("/public/email/stop", json={"token": stop}).status_code == 204
    assert status(client, user)["accountant"] is None
    response = client.post("/public/exports/info", json={"token": download})
    assert (response.status_code, response.json()["code"]) == (404, "export.invalid_link")


# --- Privacy --------------------------------------------------------------------------------------


def test_nothing_identifying_is_logged_or_audited(
    client: TestClient,
    user: SignedInUser,
    fake: FakeSender,
    worker: Worker,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    token = accountant_with_link(client, fake, worker, user)
    client.post("/public/exports/download", json={"token": token})
    tokens = [token_in(email, page) for email in fake.sent for page in ("email/stop",)]
    for secret in [ACCOUNTANT, token, *tokens]:
        assert secret not in caplog.text
    with client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        actions = set(session.scalars(select(AuditEvent.action)))
    assert {
        "email.requested",
        "email.confirmed",
        "export.link_sent",
        "export.downloaded_by_link",
    } <= actions


def test_the_account_export_holds_the_addresses_and_deletion_removes_them(
    client: TestClient, user: SignedInUser, fake: FakeSender
) -> None:
    confirm(client, fake, user, "notes", ME)
    confirm(client, fake, user, "accountant", ACCOUNTANT)
    archive = zipfile.ZipFile(io.BytesIO(client.get("/me/export", headers=user.headers).content))
    data = archive.read("data.json").decode()
    assert ME in data and ACCOUNTANT in data
    assert "token" not in data

    assert (
        client.request("DELETE", "/me", headers=user.headers, json=CONFIRM_DELETE).status_code
        == 204
    )
    with client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        assert session.scalars(select(EmailRecipient)).all() == []


def test_addresses_never_confirmed_are_deleted_after_30_days(
    client: TestClient, user: SignedInUser, fake: FakeSender
) -> None:
    request(client, user, "notes", ME)
    confirm(client, fake, user, "accountant", ACCOUNTANT)
    with client.app.state.session_factory.begin() as session:  # type: ignore[attr-defined]
        session.execute(
            update(EmailRecipient).values(confirm_sent_at=datetime.now(UTC) - timedelta(days=31))
        )
    with client.app.state.session_factory.begin() as session:  # type: ignore[attr-defined]
        notify.purge_unconfirmed(session, datetime.now(UTC))
    assert status(client, user)["notes"] is None  # never confirmed: gone
    assert status(client, user)["accountant"] is not None  # confirmed: kept


# --- The scheduled job ----------------------------------------------------------------------------


def test_the_sweep_sends_what_is_due_with_the_configured_sender(
    client: TestClient, user: SignedInUser, fake: FakeSender, settings: Settings, tmp_path: Path
) -> None:
    confirm(client, fake, user, "notes", ME)
    needs_check(client, user, datetime.now(UTC) - timedelta(minutes=5))
    with client.app.state.session_factory.begin() as session:  # type: ignore[attr-defined]
        session.execute(
            update(EmailRecipient).values(confirmed_at=datetime.now(UTC) - timedelta(hours=1))
        )
    folder = settings.model_copy(
        update={"email_sender_kind": "folder", "email_folder": str(tmp_path)}
    )
    sweep.send_due_emails(folder, datetime.now(BERLIN).replace(hour=8))
    (written,) = list(tmp_path.glob("*.eml"))
    assert f"To: {ME}" in written.read_text(encoding="utf-8")
