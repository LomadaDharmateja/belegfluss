"""The n8n workflow end to end (M6a, ADR-0030/0031): simulated Mailgun posts → n8n → the real API.

Builds automation/n8n (the image that is deployed) and runs it in Docker; the API runs in this
process on a local port. Emails are simulated exactly like Mailgun posts them: multipart form data
with `attachment-N` files, `message-headers` as a JSON string, and an HMAC-SHA256 signature.

Slow (pulls n8n, about 375 MB, once), so it runs only when BELEGFLUSS_WORKFLOW_TESTS=1: in CI in
.github/workflows/automation.yml, locally on demand.
"""

import hashlib
import hmac
import io
import json
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import uuid
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
import requests
import uvicorn
from sqlalchemy import select
from sqlalchemy.orm import Session
from testcontainers.core.container import DockerContainer

from belegfluss import inbound
from belegfluss.main import create_app
from belegfluss.models import Document, InboundAddress, InboundEmail, Organization
from belegfluss.settings import Settings
from tests.conftest import REPO_ROOT, system_sessions

pytestmark = pytest.mark.skipif(
    os.environ.get("BELEGFLUSS_WORKFLOW_TESTS") != "1",
    reason="workflow test: set BELEGFLUSS_WORKFLOW_TESTS=1 (needs Docker, pulls n8n)",
)

AUTOMATION_KEY = "workflow-test-key-" + secrets.token_hex(16)
SIGNING_KEY = "workflow-test-signing-key"
DOMAIN = "in.example.test"
IMAGE = "belegfluss-automation:test"
XRECHNUNG = (REPO_ROOT / "apps/web/public/samples/xrechnung.xml").read_bytes()
PDF = b"%PDF-1.7\n1 0 obj << /Type /Catalog >> endobj\ntrailer << /Root 1 0 R >>\n%%EOF\n"
LOGO = b"\x89PNG\r\n\x1a\n" + b"\x00" * 3000


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


@pytest.fixture(scope="module")
def api(migrated_db: str, azurite_connection_string: str) -> Iterator[Any]:
    """The real API on a local port, reachable from containers as host.docker.internal."""
    settings = Settings(
        database_url=migrated_db,
        storage_connection_string=azurite_connection_string,
        blob_container=f"wf-{uuid.uuid4().hex[:12]}",
        queue_name=f"wf-{uuid.uuid4().hex[:12]}",
        automation_api_key=AUTOMATION_KEY,
        mailgun_signing_key=SIGNING_KEY,
        inbound_mail_domain=DOMAIN,
    )
    app = create_app(settings)
    port = _free_port()
    # On Linux the container reaches the host through the Docker bridge, so listen on all
    # interfaces there; Docker Desktop forwards host.docker.internal to the host's loopback.
    host = "0.0.0.0" if sys.platform.startswith("linux") else "127.0.0.1"  # noqa: S104
    server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    app.state.port = port
    yield app
    server.should_exit = True
    thread.join(timeout=10)
    app.state.engine.dispose()


@pytest.fixture(scope="module")
def n8n_container(api: Any) -> Iterator[DockerContainer]:
    """The automation image, built from automation/n8n like the release pipeline does."""
    subprocess.run(  # noqa: S603
        ["docker", "build", "--quiet", "--tag", IMAGE, "automation/n8n"],  # noqa: S607
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
    )
    container = (
        DockerContainer(IMAGE)
        .with_exposed_ports(5678)
        .with_env("BELEGFLUSS_API_URL", f"http://host.docker.internal:{api.state.port}")
        .with_env("BELEGFLUSS_AUTOMATION_API_KEY", AUTOMATION_KEY)
        .with_kwargs(extra_hosts={"host.docker.internal": "host-gateway"})
    )
    with container:
        yield container


@pytest.fixture(scope="module")
def n8n(n8n_container: DockerContainer) -> str:
    """The webhook URL, once n8n has registered the workflow."""
    url = (
        f"http://{n8n_container.get_container_host_ip().replace('localhost', '127.0.0.1')}"
        f":{n8n_container.get_exposed_port(5678)}/webhook/inbound-email"
    )
    _wait_until_registered(url)
    return url


def _wait_until_registered(url: str) -> None:
    """Until the workflow answers itself: an unsigned post is refused with 406.

    Before that, n8n answers other things while it starts (503, or "Cannot POST" 404 before /webhook
    is mounted, or its own 404 until the workflow is registered), so only the 406 counts.
    """
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        try:
            if requests.post(url, data={"recipient": "x"}, timeout=30).status_code == 406:
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    raise TimeoutError("the n8n webhook did not come up")


@pytest.fixture
def address(api: Any) -> Iterator[tuple[str, uuid.UUID]]:
    """An organisation with its inbox on (made directly in the database: no sign-in needed)."""
    token = inbound.new_token()
    org = Organization(name="Workflow test")
    with system_sessions(api.state)() as session:
        session.add(org)
        session.flush()
        session.add(InboundAddress(org_id=org.id, token_hash=inbound.hash_text(token)))
        session.commit()
        org_id = org.id
    yield f"{token}@{DOMAIN}", org_id
    with system_sessions(api.state)() as session:
        session.delete(session.get(Organization, org_id))
        session.commit()


def mailgun_post(
    url: str,
    recipient: str,
    attachments: list[tuple[str, bytes, str]],
    *,
    message_id: str = "<invoice-7@supplier.example>",
    inline: dict[str, str] | None = None,
    html: str | None = None,
    spam: bool = False,
    signing_key: str = SIGNING_KEY,
    token: str | None = None,
) -> requests.Response:
    """Post an email the way a Mailgun route does (form fields per its receive-http docs)."""
    timestamp = str(int(time.time()))
    token = token or secrets.token_hex(25)
    signature = hmac.new(
        signing_key.encode(), (timestamp + token).encode(), hashlib.sha256
    ).hexdigest()
    headers = [["Message-Id", message_id], ["Subject", "Rechnung 4711"]]
    if spam:
        headers.append(["X-Mailgun-Sflag", "Yes"])
    data = {
        "recipient": recipient,
        "sender": "billing@supplier.example",
        "from": "Supplier <billing@supplier.example>",
        "subject": "Rechnung 4711",
        "body-plain": "Anbei die Rechnung.",
        "message-headers": json.dumps(headers),
        "timestamp": timestamp,
        "token": token,
        "signature": signature,
        "attachment-count": str(len(attachments)),
    }
    if inline:
        data["content-id-map"] = json.dumps(inline)
    if html is not None:
        data["body-html"] = html
    files = [
        (f"attachment-{n}", (name, content, media_type))
        for n, (name, content, media_type) in enumerate(attachments, start=1)
    ]
    return requests.post(url, data=data, files=files or None, timeout=120)


def _documents(api: Any, org_id: uuid.UUID) -> list[Document]:
    with system_sessions(api.state)() as session:
        return list(session.scalars(select(Document).where(Document.org_id == org_id)).all())


def _emails(session: Session, org_id: uuid.UUID) -> list[InboundEmail]:
    return list(session.scalars(select(InboundEmail).where(InboundEmail.org_id == org_id)).all())


def test_the_wait_ends_only_on_the_workflows_own_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    # Regression (CI, 2026-12-07): the wait ended on an answer from n8n while it was still
    # starting, before /webhook was mounted; every test then got "Cannot POST /webhook/..." (404).
    answers = iter([503, 404, 406])
    calls: list[str] = []

    def post(url: str, **_: Any) -> requests.Response:
        calls.append(url)
        response = requests.Response()
        response.status_code = next(answers)
        return response

    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(time, "sleep", lambda _: None)

    _wait_until_registered("http://n8n.test/webhook/inbound-email")

    assert len(calls) == 3


def test_a_forwarded_xrechnung_arrives_once_however_often_it_is_sent(
    n8n: str, api: Any, address: tuple[str, uuid.UUID]
) -> None:
    recipient, org_id = address
    attachment = ("rechnung.xml", XRECHNUNG, "application/xml")

    first = mailgun_post(n8n, recipient, [attachment])
    assert first.status_code == 200, first.text
    again = mailgun_post(n8n, recipient, [attachment])  # Mailgun's retry or a second forward
    assert again.status_code == 200, again.text

    documents = _documents(api, org_id)
    assert [(d.source, d.original_filename) for d in documents] == [("email", "rechnung.xml")]
    assert api.state.blob_store.read(documents[0].blob_name) == XRECHNUNG


def test_invoices_are_kept_and_the_rest_is_left_out(
    n8n: str, api: Any, address: tuple[str, uuid.UUID]
) -> None:
    recipient, org_id = address
    response = mailgun_post(
        n8n,
        recipient,
        [
            ("rechnung.pdf", PDF, "application/pdf"),
            ("image001.png", LOGO, "image/png"),  # shown inside the email: never sent to the API
            ("agb.txt", b"Allgemeine Geschaeftsbedingungen", "text/plain"),
        ],
        message_id="<mixed@supplier.example>",
        inline={"<image001.png@01DA>": "attachment-2"},
        html='<p>Anbei die Rechnung.</p><img src="cid:image001.png@01DA" alt="Logo">',
    )
    assert response.status_code == 200, response.text
    assert [d.original_filename for d in _documents(api, org_id)] == ["rechnung.pdf"]
    with system_sessions(api.state)() as session:
        (email,) = _emails(session, org_id)
        assert (email.accepted, email.duplicates, email.rejected) == (1, 0, 1)


def test_an_attachment_with_a_content_id_the_email_does_not_show_is_kept(
    n8n: str, api: Any, address: tuple[str, uuid.UUID]
) -> None:
    # Regression (prod, 2026-12-14): Gmail gives every attachment a Content-ID, so Mailgun lists it
    # in content-id-map although the email never shows it (no "cid:" in the HTML). The workflow
    # took the map alone as "shown inside the email" and dropped the forwarded XRechnung.
    recipient, org_id = address
    response = mailgun_post(
        n8n,
        recipient,
        [("xrechnung.xml", XRECHNUNG, "application/xml")],
        message_id="<gmail-style@mail.example>",
        inline={"<f_mj5k2x1q0>": "attachment-1"},
        html='<div dir="ltr">Anbei die Rechnung.</div>',
    )
    assert response.status_code == 200, response.text
    assert [d.original_filename for d in _documents(api, org_id)] == ["xrechnung.xml"]


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"signing_key": "forged"}, 406),
        ({"spam": True}, 406),
    ],
)
def test_forged_and_spam_emails_are_refused_without_retry(
    n8n: str, api: Any, address: tuple[str, uuid.UUID], change: dict[str, Any], expected: int
) -> None:
    recipient, org_id = address
    response = mailgun_post(n8n, recipient, [("r.pdf", PDF + b"1", "application/pdf")], **change)
    assert response.status_code == expected
    assert _documents(api, org_id) == []
    with system_sessions(api.state)() as session:
        assert _emails(session, org_id) == []


def test_an_unknown_address_is_refused_without_retry(n8n: str) -> None:
    response = mailgun_post(n8n, f"{'c' * 26}@{DOMAIN}", [("r.pdf", PDF, "application/pdf")])
    assert response.status_code == 406


def test_an_email_without_attachments_shows_in_the_activity(
    n8n: str, api: Any, address: tuple[str, uuid.UUID]
) -> None:
    recipient, org_id = address
    response = mailgun_post(n8n, recipient, [], message_id="<link-only@supplier.example>")
    assert response.status_code == 200, response.text
    with system_sessions(api.state)() as session:
        (email,) = _emails(session, org_id)
        assert (email.accepted, email.duplicates, email.rejected) == (0, 0, 0)


def test_at_most_ten_attachments_are_taken_from_one_email(
    n8n: str, api: Any, address: tuple[str, uuid.UUID]
) -> None:
    recipient, org_id = address
    pdfs = [(f"r{n}.pdf", PDF + str(n).encode(), "application/pdf") for n in range(1, 13)]
    response = mailgun_post(n8n, recipient, pdfs, message_id="<twelve@supplier.example>")
    assert response.status_code == 200, response.text
    names = sorted(d.original_filename for d in _documents(api, org_id))
    assert names == sorted(f"r{n}.pdf" for n in range(1, 11))


def _stored_runs_and_files(container: DockerContainer) -> tuple[int, int]:
    """n8n's runs in its database (soft-deleted ones included) and its run files (attachments)."""
    stream, _ = container.get_wrapped_container().get_archive("/home/node/.n8n")
    with tempfile.TemporaryDirectory() as folder:
        with tarfile.open(fileobj=io.BytesIO(b"".join(stream))) as archive:
            archive.extractall(folder, filter="data")
        home = Path(folder, ".n8n")
        files = sum(1 for path in (home / "storage").rglob("*") if path.is_file())
        with closing(sqlite3.connect(home / "database.sqlite")) as database:
            (runs,) = database.execute("SELECT count(*) FROM execution_entity").fetchone()
    return runs, files


def test_n8n_keeps_no_copy_of_an_email(
    n8n: str, n8n_container: DockerContainer, address: tuple[str, uuid.UUID]
) -> None:
    """The privacy policy says the sender, subject and text are not stored. n8n first only marks a
    finished run as deleted; the run, with the whole email and its attachments, must be gone
    within about a minute (EXECUTIONS_DATA_HARD_DELETE_BUFFER=0, checked every minute)."""
    recipient, _ = address
    response = mailgun_post(n8n, recipient, [("rechnung.xml", XRECHNUNG, "application/xml")])
    assert response.status_code == 200, response.text

    deadline = time.monotonic() + 150
    while (stored := _stored_runs_and_files(n8n_container)) != (0, 0):
        if time.monotonic() > deadline:
            pytest.fail(f"n8n still holds runs and files (runs, files): {stored}")
        time.sleep(5)
