import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from belegfluss import audit, export
from belegfluss.db import get_session
from belegfluss.errors import error_responses
from belegfluss.export import build_zip
from belegfluss.models import Membership
from belegfluss.storage import BlobStore
from belegfluss.tenancy import require_membership

router = APIRouter(prefix="/orgs/{org_id}/export", tags=["export"])


@router.get(
    "",
    response_class=Response,
    responses={
        200: {
            "content": {"application/zip": {}},
            "description": "ZIP with originals + summary.csv",
        },
        **error_responses(401, 403, 404, 413),
    },
)
def export_for_accountant(
    org_id: uuid.UUID,
    request: Request,
    membership: Annotated[Membership, Depends(require_membership)],
    session: Annotated[Session, Depends(get_session)],
    from_date: Annotated[date | None, Query(alias="from")] = None,
    to_date: Annotated[date | None, Query(alias="to")] = None,
    lang: Literal["de", "en"] = "de",
) -> Response:
    """Approved documents (by invoice date, or upload date if nothing was read) as a ZIP for the
    accountant: originals unchanged plus summary.csv (ADR-0009)."""
    items = export.collect(session, org_id, from_date, to_date)
    store: BlobStore = request.app.state.blob_store
    content = build_zip(items, store.read, lang)
    audit.record(session, "export.created", org_id=org_id, actor_user_id=membership.user_id)
    session.commit()
    period = f"{from_date or 'start'}_{to_date or 'today'}"
    return Response(
        content,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="belegfluss-export-{period}.zip"'},
    )
