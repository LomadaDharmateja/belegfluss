"""Taking in an original file: the same steps for an upload and for an email attachment (ADR-0031).

1. `check_upload` (uploads.py): size, type from the content, SHA-256.
2. `find_existing`: the same bytes in the same organisation are the same document (no duplicates).
3. `store_new`: write the blob, create the row, audit, commit, enqueue for processing.

The caller decides what happens in between (the email route applies its daily caps there).
"""

import logging
import uuid
from dataclasses import dataclass
from typing import BinaryIO

from azure.core.exceptions import AzureError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from belegfluss import audit
from belegfluss.models import Document
from belegfluss.queue import DocumentQueue
from belegfluss.storage import BlobStore
from belegfluss.uploads import CheckedUpload, safe_filename

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Stored:
    document: Document
    duplicate: bool


def find_existing(session: Session, org_id: uuid.UUID, sha256: str) -> Document | None:
    return session.scalars(
        select(Document).where(Document.org_id == org_id, Document.sha256 == sha256)
    ).one_or_none()


def store_new(
    session: Session,
    store: BlobStore,
    queue: DocumentQueue,
    *,
    org_id: uuid.UUID,
    checked: CheckedUpload,
    stream: BinaryIO,
    filename: str | None,
    source: str,
    uploaded_by: uuid.UUID | None,
    audit_action: str,
) -> Stored:
    """Store the original unchanged and queue it. A parallel upload of the same bytes that wins the
    race is reported as a duplicate."""
    blob_name = store.put_original(org_id, checked.sha256, stream, checked.media_type)
    document = Document(
        org_id=org_id,
        sha256=checked.sha256,
        media_type=checked.media_type,
        size_bytes=checked.size_bytes,
        original_filename=safe_filename(filename),
        blob_name=blob_name,
        source=source,
        uploaded_by=uploaded_by,
    )
    session.add(document)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        winner = session.scalars(
            select(Document).where(Document.org_id == org_id, Document.sha256 == checked.sha256)
        ).one()
        return Stored(winner, duplicate=True)
    audit.record(
        session, audit_action, org_id=org_id, actor_user_id=uploaded_by, target_id=document.id
    )
    session.commit()
    enqueue(queue, document.id)
    return Stored(document, duplicate=False)


def enqueue(queue: DocumentQueue, document_id: uuid.UUID) -> None:
    """Ask the worker to process the document. If this fails, the sweeper picks it up later."""
    try:
        queue.send(document_id)
    except AzureError as exc:
        logger.warning("document %s: enqueue failed (%s)", document_id, type(exc).__name__)
