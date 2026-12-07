"""Settings → Email notifications and Accountant (M6b, ADR-0032).

A member sets an address; it gets a confirmation link (double opt-in) and nothing else until it is
confirmed. "notes" belongs to the signed-in member; "accountant" to the organisation. Confirmation
emails are capped, so the app can't be used to send email to strangers.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from belegfluss import audit, mail, notify
from belegfluss.db import get_session
from belegfluss.errors import AppError, error_responses
from belegfluss.mail import EmailSender, SendError
from belegfluss.models import AuditEvent, EmailRecipient, ExportLink, Membership, Organization
from belegfluss.schemas import EmailAddressIn, EmailRecipientOut, EmailStatusOut, ExportLinkOut
from belegfluss.settings import Settings
from belegfluss.tenancy import require_membership

router = APIRouter(prefix="/orgs/{org_id}/email", tags=["email"])

Kind = Literal["notes", "accountant"]
CONFIRMATIONS_PER_ORG_PER_DAY = 3
CONFIRMATIONS_PER_DAY = 20


def _recipient(
    session: Session, org_id: uuid.UUID, kind: Kind, user_id: uuid.UUID
) -> EmailRecipient | None:
    owner = (
        EmailRecipient.user_id == user_id if kind == "notes" else EmailRecipient.user_id.is_(None)
    )
    return session.scalar(
        select(EmailRecipient).where(
            EmailRecipient.org_id == org_id, EmailRecipient.kind == kind, owner
        )
    )


def _out(recipient: EmailRecipient) -> EmailRecipientOut:
    return EmailRecipientOut(
        address=recipient.address,
        language=recipient.language,
        confirmed=recipient.confirmed_at is not None,
        requested_at=recipient.confirm_sent_at,
        confirmed_at=recipient.confirmed_at,
    )


def _out_or_none(recipient: EmailRecipient | None) -> EmailRecipientOut | None:
    return _out(recipient) if recipient is not None else None


def revoke_links(session: Session, org_id: uuid.UUID, now: datetime) -> None:
    session.execute(
        update(ExportLink)
        .where(ExportLink.org_id == org_id, ExportLink.revoked_at.is_(None))
        .values(revoked_at=now)
    )


@router.get("", response_model=EmailStatusOut, responses=error_responses(401, 403, 404))
def email_status(
    org_id: uuid.UUID,
    request: Request,
    membership: Annotated[Membership, Depends(require_membership)],
    session: Annotated[Session, Depends(get_session)],
) -> EmailStatusOut:
    last = session.scalar(
        select(ExportLink)
        .where(ExportLink.org_id == org_id)
        .order_by(ExportLink.period_start.desc())
        .limit(1)
    )
    return EmailStatusOut(
        available=request.app.state.email_sender is not None,
        notes=_out_or_none(_recipient(session, org_id, "notes", membership.user_id)),
        accountant=_out_or_none(_recipient(session, org_id, "accountant", membership.user_id)),
        last_link=ExportLinkOut(
            period_start=last.period_start,
            period_end=last.period_end,
            sent_at=last.emailed_at,
            expires_at=last.expires_at,
            downloads=last.downloads,
            revoked=last.revoked_at is not None,
        )
        if last
        else None,
    )


@router.put(
    "/{kind}",
    response_model=EmailRecipientOut,
    status_code=202,
    responses=error_responses(401, 403, 404, 429, 502, 503),
)
def set_address(
    org_id: uuid.UUID,
    kind: Kind,
    body: EmailAddressIn,
    request: Request,
    membership: Annotated[Membership, Depends(require_membership)],
    session: Annotated[Session, Depends(get_session)],
) -> EmailRecipientOut:
    """Set (or change) the address and send it a confirmation link. Until it is confirmed,
    nothing else is sent. A new accountant address ends the open download links."""
    sender: EmailSender | None = request.app.state.email_sender
    if sender is None:
        raise AppError(503, "email.unavailable", "Sending email isn't set up yet.")
    now = datetime.now(UTC)
    requested = select(func.count()).where(
        AuditEvent.action == "email.requested", AuditEvent.at > now - timedelta(days=1)
    )
    if (session.scalar(requested.where(AuditEvent.org_id == org_id)) or 0) >= (
        CONFIRMATIONS_PER_ORG_PER_DAY
    ) or (session.scalar(requested) or 0) >= CONFIRMATIONS_PER_DAY:
        raise AppError(429, "email.limit_reached", "Too many confirmation emails today.")

    recipient = _recipient(session, org_id, kind, membership.user_id)
    if recipient is None:
        recipient = EmailRecipient(
            org_id=org_id,
            user_id=membership.user_id if kind == "notes" else None,
            kind=kind,
            stop_token=notify.new_token(),
        )
        session.add(recipient)
    token = notify.new_token()
    recipient.address = body.address
    recipient.language = body.language
    recipient.confirm_token_hash = notify.hash_token(token)
    recipient.confirm_sent_at = now
    recipient.confirmed_at = None
    recipient.last_note_at = None
    if kind == "accountant":
        revoke_links(session, org_id, now)
    session.flush()
    audit.record(
        session,
        "email.requested",
        org_id=org_id,
        actor_user_id=membership.user_id,
        target_id=recipient.id,
    )
    session.commit()

    settings: Settings = request.app.state.settings
    organization = session.get_one(Organization, org_id)
    email = mail.confirmation(
        kind,
        body.language,
        body.address,
        notify.link(settings, "email/confirm", token),
        organization.name,
    )
    try:
        sender.send(email)
    except SendError as error:
        raise AppError(
            502, "email.send_failed", "The confirmation email couldn't be sent. Try again."
        ) from error
    return _out(recipient)


@router.delete("/{kind}", status_code=204, responses=error_responses(401, 403, 404))
def turn_off(
    org_id: uuid.UUID,
    kind: Kind,
    membership: Annotated[Membership, Depends(require_membership)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    """Stop these emails. For the accountant, open download links stop working at once."""
    recipient = _recipient(session, org_id, kind, membership.user_id)
    if kind == "accountant":
        revoke_links(session, org_id, datetime.now(UTC))
    if recipient is not None:
        session.delete(recipient)
        audit.record(
            session,
            "email.turned_off",
            org_id=org_id,
            actor_user_id=membership.user_id,
            target_id=recipient.id,
        )
    session.commit()
    return Response(status_code=204)
