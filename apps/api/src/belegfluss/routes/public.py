"""Routes behind the links in Belegfluss emails (M6b, ADR-0032). No sign-in: the token is the key.

Every token arrives in the request body, never in the URL, so it can't end up in request logs. The
web pages read it from the link's fragment (#...). Unknown, used, expired and revoked tokens all get
the same 404, so the answer reveals nothing about which tokens exist.
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from belegfluss import audit, export, notify
from belegfluss.db import get_system_session
from belegfluss.errors import AppError, error_responses
from belegfluss.models import EmailRecipient, ExportLink, Organization
from belegfluss.routes.email import revoke_links
from belegfluss.schemas import ExportLinkInfoOut, TokenIn
from belegfluss.storage import BlobStore

router = APIRouter(prefix="/public", tags=["public"])


def _invalid_email_link() -> AppError:
    return AppError(404, "email.invalid_link", "This link is no longer valid.")


@router.post("/email/confirm", status_code=204, responses=error_responses(404))
def confirm_address(
    body: TokenIn, session: Annotated[Session, Depends(get_system_session)]
) -> Response:
    """The confirmation link of the double opt-in. Valid for 7 days, once."""
    now = datetime.now(UTC)
    recipient = session.scalar(
        select(EmailRecipient).where(
            EmailRecipient.confirm_token_hash == notify.hash_token(body.token)
        )
    )
    if recipient is None or recipient.confirm_sent_at < now - notify.CONFIRM_VALID:
        raise _invalid_email_link()
    recipient.confirmed_at = now
    recipient.confirm_token_hash = None
    audit.record(
        session, "email.confirmed", org_id=recipient.org_id, actor_user_id=None,
        target_id=recipient.id,
    )  # fmt: skip
    session.commit()
    return Response(status_code=204)


@router.post("/email/stop", status_code=204, responses=error_responses(404))
def stop_emails(
    body: TokenIn, session: Annotated[Session, Depends(get_system_session)]
) -> Response:
    """The stop link in a note or a monthly link: no more emails of that kind to this address
    (the notes and the accountant are separate). For the accountant, open download links end too."""
    recipient = session.scalar(
        select(EmailRecipient).where(EmailRecipient.stop_token == body.token)
    )
    if recipient is None:
        raise _invalid_email_link()
    if recipient.kind == "accountant":
        revoke_links(session, recipient.org_id, datetime.now(UTC))
    session.delete(recipient)
    audit.record(
        session, "email.stopped", org_id=recipient.org_id, actor_user_id=None,
        target_id=recipient.id,
    )  # fmt: skip
    session.commit()
    return Response(status_code=204)


def _valid_link(session: Session, token: str) -> ExportLink:
    link = session.scalar(
        select(ExportLink).where(ExportLink.token_hash == notify.hash_token(token))
    )
    if link is None or link.revoked_at is not None or link.expires_at <= datetime.now(UTC):
        raise AppError(404, "export.invalid_link", "This download link is no longer valid.")
    return link


@router.post("/exports/info", response_model=ExportLinkInfoOut, responses=error_responses(404))
def link_info(
    body: TokenIn, session: Annotated[Session, Depends(get_system_session)]
) -> ExportLinkInfoOut:
    """What the download page shows before the download: whose documents, which month, how many."""
    link = _valid_link(session, body.token)
    return ExportLinkInfoOut(
        organization=session.get_one(Organization, link.org_id).name,
        period_start=link.period_start,
        period_end=link.period_end,
        documents=export.count_approved(session, link.org_id, link.period_start, link.period_end),
        expires_at=link.expires_at,
    )


@router.post(
    "/exports/download",
    response_class=Response,
    responses={
        200: {
            "content": {"application/zip": {}},
            "description": "ZIP with originals + summary.csv",
        },
        **error_responses(404, 413),
    },
)
def download(
    body: TokenIn, request: Request, session: Annotated[Session, Depends(get_system_session)]
) -> Response:
    """The month's approved documents as they are now, built like the export in Settings."""
    link = _valid_link(session, body.token)
    items = export.collect(session, link.org_id, link.period_start, link.period_end)
    store: BlobStore = request.app.state.blob_store
    content = export.build_zip(items, store.read, "en" if link.language == "en" else "de")
    link.downloads += 1
    audit.record(
        session, "export.downloaded_by_link", org_id=link.org_id, actor_user_id=None,
        target_id=link.id,
    )  # fmt: skip
    session.commit()
    name = f"belegfluss-{link.period_start:%Y-%m}.zip"
    return Response(
        content,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
