"""The pilot report (M5c, ADR-0028): scripts/pilot/report.sql against real rows.

The script runs it with psql, which fills in the variable `exclude_oids`; here the test does that.
"""

import hashlib
import re
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from belegfluss.legal import TERMS_VERSION
from belegfluss.models import Document, User
from tests.conftest import SignedInUser
from tests.test_account import read_document, session_of
from tests.test_pipeline import CII, upload

REPO = Path(__file__).resolve().parents[3]
REPORT = REPO / "scripts" / "pilot" / "report.sql"
SAMPLES = REPO / "apps" / "web" / "public" / "samples"
SAMPLE_FILES = {"xrechnung.xml": "application/xml", "rechnung.pdf": "application/pdf"}
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")

Rows = dict[tuple[str, str], tuple[int, int | None]]


def run_report(client: TestClient, exclude: list[str] | None = None) -> Rows:
    literal = "'" + ",".join(exclude or []) + "'"  # what psql makes of :'exclude_oids'
    sql = REPORT.read_text(encoding="utf-8").replace(":'exclude_oids'", literal)
    # A plain session with no row-level security scope, like the owner's psql session: the report
    # must set its own scope (ADR-0038), or every count would be 0.
    engine = client.app.state.engine  # type: ignore[attr-defined]
    with Session(engine) as session, session.begin():
        session.execute(text("SET TRANSACTION READ ONLY"))  # as in the script's session
        # Statement by statement, as psql runs the file; the last one is the report.
        *setup, report = [part for part in sql.split(";\n") if part.strip()]
        for statement in setup:
            session.connection().exec_driver_sql(statement)
        rows = session.connection().exec_driver_sql(report).all()
    return {(section, item): (value, of_total) for section, item, value, of_total in rows}


def oid_of(client: TestClient, user: SignedInUser) -> str:
    with session_of(client) as session:
        return str(session.get_one(User, uuid.UUID(user.user_id)).idp_object_id)


def set_status(client: TestClient, document_id: uuid.UUID, status: str) -> None:
    with session_of(client) as session, session.begin():
        session.get_one(Document, document_id).status = status


def upload_samples(client: TestClient, user: SignedInUser) -> None:
    for name, media_type in SAMPLE_FILES.items():
        upload(client, user, name, (SAMPLES / name).read_bytes(), media_type)


def test_the_sample_hashes_in_the_report_are_the_served_files() -> None:
    in_report = set(re.findall(r"'([0-9a-f]{64})'", REPORT.read_text(encoding="utf-8")))
    served = {hashlib.sha256((SAMPLES / name).read_bytes()).hexdigest() for name in SAMPLE_FILES}
    assert in_report == served


def test_samples_and_excluded_accounts_dont_count(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    pilot, owner = sign_in(), sign_in()
    upload_samples(client, pilot)
    real = upload(client, pilot, "real.xml", CII, "application/xml")
    set_status(client, real, "ready")
    upload_samples(client, owner)
    owners = upload(client, owner, "owner.pdf", b"%PDF-1.4 owner", "application/pdf")
    set_status(client, owners, "ready")

    rows = run_report(client, exclude=[oid_of(client, owner)])

    assert rows[("accounts", "signed up")] == (1, None)
    assert rows[("accounts", "accepted the terms")] == (1, None)
    assert rows[("real documents", "total")] == (1, None)
    assert rows[("real documents by status", "ready")] == (1, None)
    assert rows[("organisations", "processed a real document")] == (1, None)


def test_ai_corrections_count_only_for_accounts_with_research_consent(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    consenting, other = sign_in(), sign_in()
    consent = {"granted": True, "version": TERMS_VERSION}
    assert client.put("/me/research-consent", headers=consenting.headers, json=consent).is_success
    for user, marker in ((consenting, "WITH-CONSENT"), (other, "WITHOUT")):
        document_id = read_document(client, user, marker)  # AI-read, "number" corrected
        set_status(client, document_id, "approved")
    read_document(client, consenting, "NOT-APPROVED")  # not approved: not counted

    rows = run_report(client)

    section = "AI fields corrected (consenting accounts)"
    assert rows[(section, "any field")] == (1, 1)
    assert rows[(section, "number")] == (1, 1)
    assert rows[("accounts", "research consent")] == (1, None)


def test_coming_back_after_seven_days_is_counted(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    returning, once = sign_in(), sign_in()
    first = upload(client, returning, "first.xml", CII, "application/xml")
    upload(client, returning, "later.pdf", b"%PDF-1.4 later", "application/pdf")
    upload(client, once, "only.xml", CII, "application/xml")
    with session_of(client) as session, session.begin():
        session.get_one(Document, first).created_at = datetime.now(UTC) - timedelta(days=10)

    rows = run_report(client)

    assert rows[("organisations", "uploaded again 7+ days after their first upload")] == (1, 2)


def test_the_report_names_no_organisation_user_or_file(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    document_id = read_document(client, user, "SECRET-NAME")
    set_status(client, document_id, "failed")

    rows = run_report(client)

    everything = " ".join(f"{section} {item}" for section, item in rows)
    assert not UUID.search(everything)
    assert "SECRET-NAME" not in everything
    assert rows[("failed documents", "no reason")] == (1, None)
