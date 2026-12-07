"""The organisation's email inbox (Settings → Email inbox, M6a, ADR-0031)."""

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from belegfluss import audit, inbound
from belegfluss.db import get_session
from belegfluss.errors import AppError, error_responses
from belegfluss.models import InboundAddress, InboundEmail, Membership
from belegfluss.schemas import InboundAddressOut, InboundEmailOut, InboundStatusOut
from belegfluss.settings import Settings
from belegfluss.tenancy import require_membership

router = APIRouter(prefix="/orgs/{org_id}/inbound", tags=["inbound"])

RECENT_EMAILS = 10


@router.get("", response_model=InboundStatusOut, responses=error_responses(401, 403, 404))
def inbound_status(
    org_id: uuid.UUID,
    request: Request,
    _membership: Annotated[Membership, Depends(require_membership)],
    session: Annotated[Session, Depends(get_session)],
) -> InboundStatusOut:
    """Whether the inbox is on, and the last emails' counts. Never the address."""
    settings: Settings = request.app.state.settings
    address = session.get(InboundAddress, org_id)
    recent = session.scalars(
        select(InboundEmail)
        .where(InboundEmail.org_id == org_id)
        .order_by(InboundEmail.received_at.desc(), InboundEmail.id)
        .limit(RECENT_EMAILS)
    ).all()
    return InboundStatusOut(
        available=bool(settings.inbound_mail_domain),
        enabled=address is not None,
        created_at=address.created_at if address else None,
        rotated_at=address.rotated_at if address else None,
        recent=[InboundEmailOut.model_validate(email, from_attributes=True) for email in recent],
    )


@router.post(
    "/address",
    response_model=InboundAddressOut,
    status_code=201,
    responses=error_responses(401, 403, 404, 503),
)
def issue_address(
    org_id: uuid.UUID,
    request: Request,
    membership: Annotated[Membership, Depends(require_membership)],
    session: Annotated[Session, Depends(get_session)],
) -> InboundAddressOut:
    """Turn the inbox on with a new address, or replace the address: the old one stops at once."""
    settings: Settings = request.app.state.settings
    if not settings.inbound_mail_domain:
        raise AppError(503, "inbound.unavailable", "Receiving invoices by email isn't set up yet.")
    token = inbound.new_token()
    address = session.get(InboundAddress, org_id)
    if address is None:
        session.add(InboundAddress(org_id=org_id, token_hash=inbound.hash_text(token)))
    else:
        address.token_hash = inbound.hash_text(token)
        address.rotated_at = datetime.now(UTC)
    audit.record(session, "inbound.address_issued", org_id=org_id, actor_user_id=membership.user_id)
    session.commit()
    return InboundAddressOut(address=f"{token}@{settings.inbound_mail_domain}")


@router.delete("/address", status_code=204, responses=error_responses(401, 403, 404))
def turn_off(
    org_id: uuid.UUID,
    membership: Annotated[Membership, Depends(require_membership)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    """Turn the inbox off: the address stops working. The activity list stays."""
    address = session.get(InboundAddress, org_id)
    if address is not None:
        session.delete(address)
        audit.record(session, "inbound.disabled", org_id=org_id, actor_user_id=membership.user_id)
        session.commit()
    return Response(status_code=204)
