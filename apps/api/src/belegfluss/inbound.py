"""Invoices by email (M6a, ADR-0031): addresses, Mailgun signatures, replay binding, caps.

Never log or store an address, a token, a sender, a subject or a Message-Id in clear text.
"""

import base64
import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from belegfluss.models import Document, InboundAddress, InboundDelivery, InboundEmail

# Mailgun retries for 8 hours; a day covers that with room for clock and queue delays.
SIGNATURE_MAX_AGE = timedelta(hours=24)
SIGNATURE_MAX_SKEW = timedelta(minutes=5)
DELIVERY_RETENTION = timedelta(days=2)
EMAIL_ACTIVITY_RETENTION = timedelta(days=90)  # as the privacy policy says
# Logos and icons in email signatures arrive as small images; a photo of a receipt is far larger.
EMAIL_IMAGE_MIN_BYTES = 20 * 1024
EMAIL_SOURCE = "email"
# A configured key shorter than this counts as not set: a placeholder never becomes a working key.
MIN_KEY_LENGTH = 24


def new_token() -> str:
    """128 random bits, base32 in lower case: 26 characters, safe in an email address."""
    return base64.b32encode(secrets.token_bytes(16)).decode().rstrip("=").lower()


def hash_text(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def token_from_recipient(recipient: str, domain: str) -> str | None:
    """The token of `<token>@<domain>`, or None for any other address."""
    local, at, host = recipient.strip().lower().rpartition("@")
    if not at or not local or not domain or host != domain.lower():
        return None
    return local


def signature_ok(key: str, timestamp: str, token: str, signature: str, now: datetime) -> bool:
    """Mailgun's signature: hex HMAC-SHA256 of timestamp + token, with the webhook signing key."""
    if len(key) < MIN_KEY_LENGTH or not timestamp.isdigit() or len(timestamp) > 12:
        return False
    signed_at = datetime.fromtimestamp(int(timestamp), UTC)
    if not now - SIGNATURE_MAX_AGE <= signed_at <= now + SIGNATURE_MAX_SKEW:
        return False
    expected = hmac.new(key.encode(), (timestamp + token).encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.lower())


def find_address(session: Session, token: str) -> InboundAddress | None:
    return session.scalars(
        select(InboundAddress).where(InboundAddress.token_hash == hash_text(token))
    ).one_or_none()


def bind_delivery(session: Session, token: str, org_id: uuid.UUID, message_id_hash: str) -> bool:
    """Bind the signature token to this email the first time it is seen.

    True when the token belongs to this email: new, a further attachment, or Mailgun's retry with
    the original signature. False when it was seen with another email or address (a replay).
    """
    token_hash = hash_text(token)
    session.execute(
        insert(InboundDelivery)
        .values(token_hash=token_hash, org_id=org_id, message_id_hash=message_id_hash)
        .on_conflict_do_nothing(index_elements=["token_hash"])
    )
    bound = session.get(InboundDelivery, token_hash)
    return bound is not None and (bound.org_id, bound.message_id_hash) == (org_id, message_id_hash)


def record_email(session: Session, org_id: uuid.UUID, message_id_hash: str) -> uuid.UUID:
    """The activity row of this email (one per organisation and Message-Id). Returns its id."""
    session.execute(
        insert(InboundEmail)
        .values(
            id=uuid.uuid4(),
            org_id=org_id,
            message_id_hash=message_id_hash,
            accepted=0,
            duplicates=0,
            rejected=0,
        )
        .on_conflict_do_nothing(index_elements=["org_id", "message_id_hash"])
    )
    return session.scalars(
        select(InboundEmail.id).where(
            InboundEmail.org_id == org_id, InboundEmail.message_id_hash == message_id_hash
        )
    ).one()


def count(session: Session, email_id: uuid.UUID, outcome: str) -> None:
    """Add one attachment to the email's counts: accepted, duplicates or rejected."""
    column = getattr(InboundEmail, outcome)
    session.execute(
        update(InboundEmail).where(InboundEmail.id == email_id).values({outcome: column + 1})
    )


def documents_by_email_since(
    session: Session, since: datetime, org_id: uuid.UUID | None = None
) -> int:
    query = (
        select(func.count())
        .select_from(Document)
        .where(Document.source == EMAIL_SOURCE, Document.created_at >= since)
    )
    if org_id is not None:
        query = query.where(Document.org_id == org_id)
    return session.scalar(query) or 0


def purge_old(session: Session, now: datetime) -> int:
    """Remove replay-protection rows older than 2 days and email activity older than 90 days.

    Returns how many rows were removed. The caller commits.
    """
    removed = 0
    for statement in (
        delete(InboundDelivery).where(InboundDelivery.seen_at < now - DELIVERY_RETENTION),
        delete(InboundEmail).where(InboundEmail.received_at < now - EMAIL_ACTIVITY_RETENTION),
    ):
        removed += int(getattr(session.execute(statement), "rowcount", 0) or 0)
    return removed
