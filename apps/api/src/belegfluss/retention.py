"""Retention per organisation (M9b, GDPR Art. 5(1)(e) storage limitation).

An organisation may choose to have its documents deleted automatically 3, 6, 12 or 24 months
after their upload. Off by default (the owner's decision, 2026-12-11): users must keep invoices for
8 years themselves, and Belegfluss isn't their archive. The sweep runs this every 15 minutes.

Each expired document goes like a manual delete: the file first, then its rows (the invoice,
findings and reviews cascade), audited as `document.expired`. If the file can't be deleted, the
document stays and the next run tries again.
"""

import logging
import uuid
from datetime import datetime

from azure.core.exceptions import AzureError
from sqlalchemy import delete, func, literal, select
from sqlalchemy.orm import Session, sessionmaker

from belegfluss import audit
from belegfluss.models import Document, Organization
from belegfluss.storage import BlobStore

logger = logging.getLogger(__name__)

ALLOWED_MONTHS = (3, 6, 12, 24)  # also a check constraint in the database
BATCH = 100  # per run: a large backlog is worked off over several runs


def expire_documents(
    session_factory: sessionmaker[Session], store: BlobStore, now: datetime
) -> int:
    """Delete documents older than their organisation's retention. Returns how many."""
    cutoff = literal(now) - func.make_interval(0, Organization.retention_months)
    with session_factory() as session:
        expired = session.execute(
            select(Document.id, Document.org_id, Document.blob_name)
            .join(Organization, Organization.id == Document.org_id)
            .where(Organization.retention_months.is_not(None), Document.created_at < cutoff)
            .order_by(Document.created_at)
            .limit(BATCH)
        ).all()
    deleted = 0
    for document_id, org_id, blob_name in expired:
        if _expire(session_factory, store, document_id, org_id, blob_name):
            deleted += 1
    if deleted:
        logger.info("retention: deleted %d document(s)", deleted)
    return deleted


def _expire(
    session_factory: sessionmaker[Session],
    store: BlobStore,
    document_id: uuid.UUID,
    org_id: uuid.UUID,
    blob_name: str,
) -> bool:
    try:
        store.delete_original(blob_name)
    except AzureError as exc:
        logger.warning("document %s: file not deleted (%s)", document_id, type(exc).__name__)
        return False
    with session_factory.begin() as session:
        session.execute(delete(Document).where(Document.id == document_id))
        audit.record(
            session, "document.expired", org_id=org_id, actor_user_id=None, target_id=document_id
        )
    return True
