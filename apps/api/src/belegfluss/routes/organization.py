"""An organisation's own settings and record (M9b): how long documents are kept, and what happened.

- Retention: off, or 3, 6, 12 or 24 months after upload (retention.py; off by default).
- Activity: the organisation's audit events, newest first, as stored: the action, when, and
  whether it was you, another member or the system. IDs only, never content (ADR-0013).
"""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from belegfluss import audit
from belegfluss.db import get_session
from belegfluss.errors import error_responses
from belegfluss.models import AuditEvent, Membership, Organization
from belegfluss.schemas import ActivityEventOut, ActivityOut, RetentionIn, RetentionOut
from belegfluss.tenancy import require_membership

router = APIRouter(prefix="/orgs/{org_id}", tags=["organization"])


@router.get("/retention", response_model=RetentionOut, responses=error_responses(401, 403, 404))
def get_retention(
    org_id: uuid.UUID,
    _membership: Annotated[Membership, Depends(require_membership)],
    session: Annotated[Session, Depends(get_session)],
) -> RetentionOut:
    return RetentionOut(months=session.get_one(Organization, org_id).retention_months)


@router.put("/retention", status_code=204, responses=error_responses(401, 403, 404, 422))
def set_retention(
    org_id: uuid.UUID,
    body: RetentionIn,
    membership: Annotated[Membership, Depends(require_membership)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    session.get_one(Organization, org_id).retention_months = body.months
    audit.record(
        session, "retention.changed", org_id=org_id, actor_user_id=membership.user_id,
        target_id=org_id,
    )  # fmt: skip
    session.commit()
    return Response(status_code=204)


@router.get("/activity", response_model=ActivityOut, responses=error_responses(401, 403, 404))
def activity(
    org_id: uuid.UUID,
    membership: Annotated[Membership, Depends(require_membership)],
    session: Annotated[Session, Depends(get_session)],
    before: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> ActivityOut:
    """Newest first, `limit` at a time; pass `next_before` as `before` for the next page."""
    query = select(AuditEvent).where(AuditEvent.org_id == org_id)
    if before is not None:
        query = query.where(AuditEvent.at < before)
    events = session.scalars(query.order_by(AuditEvent.at.desc()).limit(limit + 1)).all()
    page = events[:limit]
    return ActivityOut(
        events=[_event_out(event, membership.user_id) for event in page],
        next_before=page[-1].at if len(events) > limit else None,
    )


def _event_out(event: AuditEvent, you: uuid.UUID) -> ActivityEventOut:
    if event.actor_user_id is None:
        actor = "system"
    elif event.actor_user_id == you:
        actor = "you"
    else:
        actor = "member"
    return ActivityEventOut(
        action=event.action, at=event.at, actor=actor, target_id=event.target_id
    )
