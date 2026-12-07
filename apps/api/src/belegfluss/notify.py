"""What is due to be sent, and sending it (M6b, ADR-0032). The sweep job runs this every 15 minutes.

- A member's daily note: from 07:00 in Berlin, at most once a day, only when documents newly need a
  check (needs_review or failed since the last note).
- The accountant's monthly link: from 07:00 on the 1st, for the previous month, if it has approved
  documents. One link per organisation and month; a failed send is retried with a new token, at
  most 3 times.

Each send is recorded before it goes out, so a retry or a second run never sends twice. A failed
note waits for the next day. Logs carry IDs and counts only.
"""

import hashlib
import logging
import secrets
import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from belegfluss import audit, export, mail
from belegfluss.mail import EmailSender, SendError
from belegfluss.models import Document, DocumentStatus, EmailRecipient, ExportLink, Organization
from belegfluss.settings import Settings

logger = logging.getLogger(__name__)

BERLIN = ZoneInfo("Europe/Berlin")
SEND_HOUR = 7
CONFIRM_VALID = timedelta(days=7)
UNCONFIRMED_KEPT = timedelta(days=30)  # then a never-confirmed address is deleted
LINK_VALID = timedelta(days=14)
LINK_ATTEMPTS = 3
NEEDS_CHECK = (DocumentStatus.NEEDS_REVIEW, DocumentStatus.FAILED)


def new_token() -> str:
    """128 random bits, URL-safe (22 characters)."""
    return secrets.token_urlsafe(16)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def link(settings: Settings, page: str, token: str) -> str:
    """A link to a web page with the token after '#', which browsers never send to a server."""
    return f"{settings.web_url.rstrip('/')}/{page}#{token}"


def previous_month(today: date) -> tuple[date, date]:
    end = today.replace(day=1) - timedelta(days=1)
    return end.replace(day=1), end


def purge_unconfirmed(session: Session, now: datetime) -> None:
    """Addresses never confirmed are deleted after 30 days (privacy policy, section 10)."""
    session.execute(
        delete(EmailRecipient).where(
            EmailRecipient.confirmed_at.is_(None),
            EmailRecipient.confirm_sent_at < now - UNCONFIRMED_KEPT,
        )
    )


def run_due(
    session_factory: sessionmaker[Session], sender: EmailSender, settings: Settings, now: datetime
) -> None:
    if now.astimezone(BERLIN).hour < SEND_HOUR:
        return
    with session_factory() as session:
        send_notes(session, sender, settings, now)
        send_links(session, sender, settings, now)


def _count_needing_check(session: Session, org_id: uuid.UUID, since: datetime | None = None) -> int:
    query = select(func.count()).where(Document.org_id == org_id, Document.status.in_(NEEDS_CHECK))
    if since is not None:
        query = query.where(Document.status_changed_at > since)
    return session.scalar(query) or 0


def send_notes(session: Session, sender: EmailSender, settings: Settings, now: datetime) -> None:
    today = now.astimezone(BERLIN).date()
    recipients = session.scalars(
        select(EmailRecipient).where(
            EmailRecipient.kind == "notes", EmailRecipient.confirmed_at.is_not(None)
        )
    ).all()
    for recipient in recipients:
        last = recipient.last_note_at
        if last is not None and last.astimezone(BERLIN).date() >= today:
            continue
        since = max(t for t in (recipient.confirmed_at, last) if t is not None)
        new = _count_needing_check(session, recipient.org_id, since)
        if new == 0:
            continue
        total = _count_needing_check(session, recipient.org_id)
        recipient.last_note_at = now
        session.commit()
        email = mail.note(
            recipient.language,  # type: ignore[arg-type]
            recipient.address,
            new,
            total,
            settings.web_url.rstrip("/") + "/",
            link(settings, "email/stop", recipient.stop_token),
        )
        try:
            sender.send(email)
        except SendError as error:
            logger.warning("daily note for recipient %s not sent: %s", recipient.id, error)


def send_links(session: Session, sender: EmailSender, settings: Settings, now: datetime) -> None:
    period_start, period_end = previous_month(now.astimezone(BERLIN).date())
    accountants = session.scalars(
        select(EmailRecipient).where(
            EmailRecipient.kind == "accountant", EmailRecipient.confirmed_at.is_not(None)
        )
    ).all()
    for accountant in accountants:
        existing = session.scalar(
            select(ExportLink).where(
                ExportLink.org_id == accountant.org_id, ExportLink.period_start == period_start
            )
        )
        if existing is None:
            if export.count_approved(session, accountant.org_id, period_start, period_end) == 0:
                continue
            existing = ExportLink(
                org_id=accountant.org_id,
                period_start=period_start,
                period_end=period_end,
                language=accountant.language,
                created_at=now,
                expires_at=now + LINK_VALID,
                attempts=0,
                downloads=0,
            )
            session.add(existing)
        elif (
            existing.emailed_at is not None
            or existing.revoked_at is not None
            or existing.attempts >= LINK_ATTEMPTS
            or existing.expires_at <= now
        ):
            continue
        _send_link(session, sender, settings, now, accountant, existing)


def _send_link(
    session: Session,
    sender: EmailSender,
    settings: Settings,
    now: datetime,
    accountant: EmailRecipient,
    export_link: ExportLink,
) -> None:
    token = new_token()  # a new token per attempt: a link that never arrived can't be used
    export_link.token_hash = hash_token(token)
    export_link.attempts += 1
    session.commit()
    organization = session.get_one(Organization, export_link.org_id)
    documents = export.count_approved(
        session, export_link.org_id, export_link.period_start, export_link.period_end
    )
    email = mail.export_link(
        accountant.language,  # type: ignore[arg-type]
        accountant.address,
        organization.name,
        export_link.period_start,
        documents,
        link(settings, "download", token),
        export_link.expires_at.astimezone(BERLIN).date(),
        link(settings, "email/stop", accountant.stop_token),
    )
    try:
        sender.send(email)
    except SendError as error:
        logger.warning(
            "monthly link %s not sent (attempt %d of %d): %s",
            export_link.id,
            export_link.attempts,
            LINK_ATTEMPTS,
            error,
        )
        return
    export_link.emailed_at = now
    audit.record(
        session, "export.link_sent", org_id=export_link.org_id, actor_user_id=None,
        target_id=export_link.id,
    )  # fmt: skip
    session.commit()
