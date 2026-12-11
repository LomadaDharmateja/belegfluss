"""Routes for the n8n workflows (M6a, ADR-0030, ADR-0031). Not for browsers: a bearer key, no user.

The n8n workflow `inbound-email` calls this once per attachment of an email that Mailgun received
(and once without a file for an email without attachments). n8n is stateless, so every check that
needs a secret or the database happens here:
1. the automation key (401), 2. Mailgun's signature and its age (403 inbound.bad_signature),
3. the address (404 inbound.unknown_address), 4. replay binding (403 inbound.replay),
5. the attachment: type and size checks, duplicates, daily caps (429), then the same intake as an
upload. An attachment that is not an invoice is answered 200 "rejected": nothing to retry.
"""

import hmac
import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Header, Request, Response, UploadFile
from sqlalchemy.orm import Session

from belegfluss import inbound, intake
from belegfluss.db import get_system_session
from belegfluss.errors import AppError, error_responses
from belegfluss.schemas import InboundResult
from belegfluss.settings import Settings
from belegfluss.uploads import check_upload

logger = logging.getLogger(__name__)


def require_automation_key(
    request: Request, authorization: Annotated[str | None, Header()] = None
) -> None:
    expected: str = request.app.state.settings.automation_api_key
    scheme, _, given = (authorization or "").partition(" ")
    usable = len(expected) >= inbound.MIN_KEY_LENGTH
    if not usable or scheme != "Bearer" or not hmac.compare_digest(given, expected):
        raise AppError(401, "auth.invalid_key", "Missing or wrong automation key.")


router = APIRouter(
    prefix="/automation", tags=["automation"], dependencies=[Depends(require_automation_key)]
)


@router.post(
    "/inbound/documents",
    response_model=InboundResult,
    status_code=201,
    responses={
        200: {"model": InboundResult, "description": "Duplicate, rejected, or no attachment"},
        **error_responses(401, 403, 404, 429),
    },
)
def receive_attachment(
    request: Request,
    response: Response,
    session: Annotated[Session, Depends(get_system_session)],
    recipient: Annotated[str, Form(max_length=320)],
    timestamp: Annotated[str, Form(max_length=20)],
    token: Annotated[str, Form(max_length=256)],
    signature: Annotated[str, Form(max_length=128)],
    message_id: Annotated[str, Form(max_length=1000)] = "",
    file: Annotated[UploadFile | None, File(description="One attachment")] = None,
) -> InboundResult:
    """One attachment of an email sent to an organisation's address."""
    settings: Settings = request.app.state.settings
    now = datetime.now(UTC)
    if not inbound.signature_ok(settings.mailgun_signing_key, timestamp, token, signature, now):
        logger.warning("inbound email refused: bad or stale signature")
        raise AppError(403, "inbound.bad_signature", "The mail service's signature is not valid.")

    address_token = inbound.token_from_recipient(recipient, settings.inbound_mail_domain)
    address = inbound.find_address(session, address_token) if address_token else None
    if address is None:
        raise AppError(404, "inbound.unknown_address", "No inbox has this address.")
    org_id = address.org_id

    # Without a Message-Id, the delivery's token stands in: retries of it are still recognised.
    message_key = inbound.hash_text(message_id.strip() or f"mailgun-token:{token}")
    if not inbound.bind_delivery(session, token, org_id, message_key):
        session.rollback()
        logger.warning("inbound email refused: signature reused for another email")
        raise AppError(403, "inbound.replay", "This signature belongs to another email.")
    email_id = inbound.record_email(session, org_id, message_key)
    session.commit()

    if file is None:
        response.status_code = 200
        return InboundResult(result="recorded")

    try:
        checked = check_upload(file.file, settings.max_upload_bytes)
        if (
            checked.media_type.startswith("image/")
            and checked.size_bytes < inbound.EMAIL_IMAGE_MIN_BYTES
        ):
            raise AppError(422, "inbound.image_too_small", "Small images are not invoices.")
    except AppError as exc:
        inbound.count(session, email_id, "rejected")
        session.commit()
        response.status_code = 200
        return InboundResult(result="rejected", reason=exc.code)

    existing = intake.find_existing(session, org_id, checked.sha256)
    if existing is None:
        since = now - timedelta(days=1)
        if (
            inbound.documents_by_email_since(session, since, org_id)
            >= settings.inbound_daily_limit_per_org
            or inbound.documents_by_email_since(session, since)
            >= settings.inbound_daily_limit_total
        ):
            inbound.count(session, email_id, "rejected")
            session.commit()
            logger.warning("inbound email: daily limit reached for organisation %s", org_id)
            raise AppError(429, "inbound.limit_reached", "Too many invoices by email today.")
        stored = intake.store_new(
            session,
            request.app.state.blob_store,
            request.app.state.queue,
            org_id=org_id,
            checked=checked,
            stream=file.file,
            filename=file.filename,
            source=inbound.EMAIL_SOURCE,
            uploaded_by=None,
            audit_action="document.received_by_email",
        )
        document, duplicate = stored.document, stored.duplicate
    else:
        document, duplicate = existing, True

    inbound.count(session, email_id, "duplicates" if duplicate else "accepted")
    session.commit()
    if duplicate:
        response.status_code = 200
        return InboundResult(result="duplicate", document_id=document.id)
    return InboundResult(result="accepted", document_id=document.id)
