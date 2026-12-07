"""A user's own data (GDPR Art. 15, 17 and 20; M5b, ADR-0027).

- Export: a ZIP with every original, unchanged, plus data.json with everything Belegfluss stores
  about the user and their organisations, and a short explanation in German and English.
- Deletion: organisations where the user is the only member are deleted completely (the database
  cascades to documents, invoices, findings, reviews and the organisation's audit log). The caller
  deletes the blobs after the commit; the sweep removes any that are left (worker.py).

No file names or invoice content in logs: this module doesn't log.
"""

import io
import json
import uuid
import zipfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from belegfluss import audit
from belegfluss.export import ExportItem, file_name
from belegfluss.models import (
    AuditEvent,
    Document,
    EmailRecipient,
    ExportLink,
    FieldReview,
    Finding,
    InboundAddress,
    InboundEmail,
    Invoice,
    Membership,
    Organization,
    SigninDeletion,
    User,
)
from belegfluss.tenancy import memberships_of

FORMAT = "belegfluss-account-export"
FORMAT_VERSION = 1

README_DE = """Ihre Daten aus Belegfluss
=========================
Erstellt: {exported_at} (UTC)

originals/   Ihre hochgeladenen Dateien, unverändert.
data.json    Alles, was Belegfluss über Sie speichert, maschinenlesbar (JSON):
             - user: Ihr Konto (Kennungen aus der Anmeldung; Zustimmungen mit Datum
               und Textversion)
             - organizations: Ihre Organisationen mit allen Belegen. Je Beleg: Angaben
               zur Datei, die gelesenen Rechnungsdaten (invoice), die Hinweise der
               Prüfung (findings), Ihre Korrekturen (reviews) und der Pfad der Datei in
               originals/ (file); dazu das Protokoll der Organisation (audit_events)
               und das E-Mail-Postfach (email_inbox: ob es an ist und je empfangener
               E-Mail Zeitpunkt und Anzahl der Anhänge; die Adresse ist nur als
               Prüfwert gespeichert und daher nicht enthalten); dazu die Adressen für
               E-Mails von Belegfluss (emails_from_belegfluss: Ihre Hinweise und die
               Adresse Ihres Steuerberaters) und die monatlichen Links an ihn, ohne
               die Links selbst
             - audit_events: das Protokoll Ihrer eigenen Kontoaktionen

Die E-Mail-Adresse Ihrer Anmeldung und Ihren Anzeigenamen speichert nicht Belegfluss
selbst, sondern der Anmeldedienst (Microsoft Entra External ID). Auf Anfrage erhalten
Sie auch diese.

Bitte denken Sie an Ihre Aufbewahrungspflicht: Rechnungen sind in der Regel 8 Jahre
aufzubewahren (§ 14b UStG, § 147 AO). Belegfluss ist kein Archiv.
"""

README_EN = """Your data from Belegfluss
=========================
Created: {exported_at} (UTC)

originals/   The files you uploaded, unchanged.
data.json    Everything Belegfluss stores about you, machine-readable (JSON):
             - user: your account (IDs from the sign-in; consents with date and text
               version)
             - organizations: your organisations with all documents. For each
               document: details of the file, the invoice data that was read
               (invoice), the check results (findings), your corrections (reviews) and
               the path of the file in originals/ (file); plus the organisation's
               activity log (audit_events) and email inbox (email_inbox: whether it
               is on, and for each received email the time and the attachment
               counts; the address is stored only as a hash, so it isn't included);
               plus the addresses for emails from Belegfluss (emails_from_belegfluss:
               your notes and your accountant's address) and the monthly links sent
               to the accountant, without the links themselves
             - audit_events: the log of your own account actions

The email address you sign in with and your display name are not stored by Belegfluss
itself but by the sign-in service (Microsoft Entra External ID). We send them on
request.

Please remember your retention duty: invoices usually have to be kept for 8 years
(§ 14b UStG, § 147 AO). Belegfluss is not an archive.
"""


@dataclass(frozen=True)
class AccountExport:
    data: dict[str, Any]
    files: list[tuple[str, str]]  # (path in the ZIP, blob name)
    total_bytes: int


def _text(value: datetime | date | Decimal | uuid.UUID | None) -> str | None:
    if value is None:
        return None
    return value.isoformat() if isinstance(value, datetime | date) else str(value)


INVOICE_FIELDS = (
    "source",
    "syntax",
    "specification_id",
    "number",
    "issue_date",
    "seller_name",
    "seller_vat_id",
    "currency",
    "net_total",
    "vat_total",
    "gross_total",
    "amount_due",
    "validation_outcome",
    "validator_engine",
    "validator_config",
    "validator_scenario",
    "pipeline_version",
    "ai_model",
    "ai_input_tokens",
    "ai_output_tokens",
    "ai_seconds",
)


def _invoice(invoice: Invoice | None) -> dict[str, Any] | None:
    if invoice is None:
        return None
    out: dict[str, Any] = {}
    for name in INVOICE_FIELDS:
        value = getattr(invoice, name)
        out[name] = value if isinstance(value, str | int | float) else _text(value)
    out["read_at"] = _text(invoice.created_at)
    out["model"] = invoice.model  # the full invoice as read (JSON as stored)
    return out


def _finding(finding: Finding) -> dict[str, Any]:
    return {
        "origin": finding.origin,
        "code": finding.code,
        "severity": finding.severity,
        "message": finding.message,
        "location": finding.location,
        "business_terms": list(finding.business_terms or []),
        "params": finding.params or {},
    }


def _review(review: FieldReview, user: User) -> dict[str, Any]:
    return {
        "field": review.field,
        "before": review.before,
        "after": review.after,
        "at": _text(review.at),
        "by_you": review.reviewed_by == user.id,
    }


def _events(events: Sequence[AuditEvent], user: User) -> list[dict[str, Any]]:
    # Other people's IDs stay out: "by_you" says whether it was this user.
    return [
        {
            "action": event.action,
            "target_id": _text(event.target_id),
            "at": _text(event.at),
            "by_you": event.actor_user_id == user.id,
        }
        for event in events
    ]


def _organization(
    session: Session, org: Organization, role: str, user: User, taken: set[str]
) -> tuple[dict[str, Any], list[tuple[str, str]], int]:
    rows = session.execute(
        select(Document, Invoice)
        .outerjoin(Invoice, Invoice.document_id == Document.id)
        .where(Document.org_id == org.id)
        .order_by(Document.created_at)
    ).all()
    findings: dict[uuid.UUID, list[Finding]] = {}
    for finding in session.scalars(
        select(Finding).where(Finding.org_id == org.id).order_by(Finding.code)
    ):
        findings.setdefault(finding.document_id, []).append(finding)
    reviews: dict[uuid.UUID, list[FieldReview]] = {}
    for review in session.scalars(
        select(FieldReview).where(FieldReview.org_id == org.id).order_by(FieldReview.at)
    ):
        reviews.setdefault(review.document_id, []).append(review)

    documents, files, total = [], [], 0
    for document, invoice in rows:
        path = "originals/" + file_name(ExportItem(document, invoice), taken)
        files.append((path, document.blob_name))
        total += document.size_bytes
        documents.append(
            {
                "id": str(document.id),
                "original_filename": document.original_filename,
                "media_type": document.media_type,
                "size_bytes": document.size_bytes,
                "sha256": document.sha256,
                "source": document.source,
                "status": document.status,
                "failure_reason": document.failure_reason,
                "uploaded_at": _text(document.created_at),
                "status_changed_at": _text(document.status_changed_at),
                "approved_at": _text(document.approved_at),
                "file": path,
                "invoice": _invoice(invoice),
                "findings": [_finding(f) for f in findings.get(document.id, [])],
                "reviews": [_review(r, user) for r in reviews.get(document.id, [])],
            }
        )
    events = session.scalars(
        select(AuditEvent).where(AuditEvent.org_id == org.id).order_by(AuditEvent.at)
    ).all()
    recipients = session.scalars(
        select(EmailRecipient)
        .where(
            EmailRecipient.org_id == org.id,
            or_(EmailRecipient.user_id.is_(None), EmailRecipient.user_id == user.id),
        )
        .order_by(EmailRecipient.created_at)
    ).all()
    links = session.scalars(
        select(ExportLink).where(ExportLink.org_id == org.id).order_by(ExportLink.period_start)
    ).all()
    address = session.get(InboundAddress, org.id)
    emails = session.scalars(
        select(InboundEmail).where(InboundEmail.org_id == org.id).order_by(InboundEmail.received_at)
    ).all()
    data = {
        "id": str(org.id),
        "name": org.name,
        "created_at": _text(org.created_at),
        "role": role,
        "documents": documents,
        "audit_events": _events(events, user),
        "email_inbox": {
            "enabled": address is not None,
            "created_at": _text(address.created_at) if address else None,
            "rotated_at": _text(address.rotated_at) if address else None,
            "emails": [
                {
                    "received_at": _text(email.received_at),
                    "accepted": email.accepted,
                    "duplicates": email.duplicates,
                    "rejected": email.rejected,
                }
                for email in emails
            ],
        },
        "emails_from_belegfluss": {
            "recipients": [
                {
                    "kind": recipient.kind,
                    "address": recipient.address,
                    "language": recipient.language,
                    "requested_at": _text(recipient.confirm_sent_at),
                    "confirmed_at": _text(recipient.confirmed_at),
                    "last_note_at": _text(recipient.last_note_at),
                }
                for recipient in recipients
            ],
            "accountant_links": [
                {
                    "period_start": link.period_start.isoformat(),
                    "period_end": link.period_end.isoformat(),
                    "sent_at": _text(link.emailed_at),
                    "expires_at": _text(link.expires_at),
                    "downloads": link.downloads,
                    "revoked_at": _text(link.revoked_at),
                }
                for link in links
            ],
        },
    }
    return data, files, total


def collect_export(session: Session, user: User) -> AccountExport:
    """Everything stored about the user, without reading any file yet (to check the size first)."""
    taken: set[str] = set()
    organizations, files, total = [], [], 0
    for membership, org in memberships_of(session, user):
        data, org_files, size = _organization(session, org, membership.role, user, taken)
        organizations.append(data)
        files += org_files
        total += size
    own_events = session.scalars(
        select(AuditEvent)
        .where(AuditEvent.org_id.is_(None), AuditEvent.actor_user_id == user.id)
        .order_by(AuditEvent.at)
    ).all()
    data = {
        "format": FORMAT,
        "format_version": FORMAT_VERSION,
        "exported_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "user": {
            "id": str(user.id),
            "created_at": _text(user.created_at),
            "sign_in": {"tenant_id": user.idp_tenant_id, "object_id": user.idp_object_id},
            "terms_version": user.terms_version,
            "terms_accepted_at": _text(user.terms_accepted_at),
            "research_consent_version": user.research_consent_version,
            "research_consent_at": _text(user.research_consent_at),
        },
        "organizations": organizations,
        "audit_events": _events(own_events, user),
    }
    return AccountExport(data, files, total)


def build_zip(export: AccountExport, read_original: Callable[[str], bytes]) -> bytes:
    buffer = io.BytesIO()
    exported_at = export.data["exported_at"]
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("LIESMICH.txt", README_DE.format(exported_at=exported_at))
        archive.writestr("README.txt", README_EN.format(exported_at=exported_at))
        archive.writestr("data.json", json.dumps(export.data, ensure_ascii=False, indent=2))
        for path, blob_name in export.files:
            archive.writestr(path, read_original(blob_name))
    return buffer.getvalue()


def delete_org(session: Session, org_id: uuid.UUID) -> None:
    """Delete an organisation; the database cascades to everything that belongs to it."""
    session.execute(delete(Organization).where(Organization.id == org_id))
    audit.record(session, "org.deleted", org_id=None, actor_user_id=None, target_id=org_id)


def delete_account(session: Session, user: User) -> list[uuid.UUID]:
    """Delete the user, and every organisation where they are the only member. Returns those
    organisations' IDs: the caller deletes their blobs after the commit."""
    org_ids = list(session.scalars(select(Membership.org_id).where(Membership.user_id == user.id)))
    sole = [
        org_id
        for org_id in org_ids
        if session.scalar(
            select(func.count()).select_from(Membership).where(Membership.org_id == org_id)
        )
        == 1
    ]
    for org_id in sole:
        delete_org(session, org_id)
    # The sign-in account (email, display name) lives in the External ID tenant: the owner's
    # script deletes it there (ADR-0027).
    session.add(SigninDeletion(idp_tenant_id=user.idp_tenant_id, idp_object_id=user.idp_object_id))
    # IDs only, and no organisation, so the event outlives it. The actor is gone too.
    audit.record(session, "user.deleted", org_id=None, actor_user_id=None, target_id=user.id)
    session.execute(delete(User).where(User.id == user.id))  # memberships cascade
    return sole
