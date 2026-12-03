"""The signed-in user: who they are, the terms and research consent, and their own data (M5b).

These routes need no accepted terms (ADR-0027): someone who doesn't accept changed terms can still
download and delete their data.
"""

import logging
from datetime import UTC, date, datetime
from typing import Annotated

from azure.core.exceptions import AzureError
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from belegfluss import account, audit
from belegfluss.db import get_session
from belegfluss.errors import AppError, error_responses
from belegfluss.export import MAX_BYTES, MAX_DOCUMENTS
from belegfluss.legal import TERMS_VERSION
from belegfluss.models import Role, User
from belegfluss.schemas import DeleteAccountIn, MeOut, OrganizationOut, ResearchConsentIn, TermsIn
from belegfluss.storage import BlobStore
from belegfluss.tenancy import current_user, memberships_of

logger = logging.getLogger("belegfluss.account")

router = APIRouter(tags=["me"])


@router.get("/me", response_model=MeOut, responses=error_responses(401, 403))
def get_me(
    user: Annotated[User, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> MeOut:
    """The signed-in user and their organisations. The first call creates both."""
    orgs = [
        OrganizationOut(id=org.id, name=org.name, role=Role(membership.role))
        for membership, org in memberships_of(session, user)
    ]
    return MeOut(
        user_id=user.id,
        organizations=orgs,
        terms_version=TERMS_VERSION,
        terms_accepted=user.terms_version == TERMS_VERSION,
        research_consent=user.research_consent_at is not None,
    )


@router.post("/me/terms", status_code=204, responses=error_responses(401, 403, 409))
def accept_terms(
    body: TermsIn,
    user: Annotated[User, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    """Accept the terms (with the data processing agreement) of the current version."""
    if body.version != TERMS_VERSION:
        raise AppError(409, "terms.outdated", "These are not the current terms: reload the page.")
    user.terms_version = TERMS_VERSION
    user.terms_accepted_at = datetime.now(UTC)
    audit.record(session, "terms.accepted", org_id=None, actor_user_id=user.id)
    session.commit()
    return Response(status_code=204)


@router.put("/me/research-consent", status_code=204, responses=error_responses(401, 403, 409))
def set_research_consent(
    body: ResearchConsentIn,
    user: Annotated[User, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    """Give or withdraw the optional consent to use documents and corrections for measuring and
    improving reading accuracy. Withdrawing is always possible and takes effect at once."""
    if body.version != TERMS_VERSION:
        raise AppError(409, "consent.outdated", "This is not the current text: reload the page.")
    if body.granted:
        user.research_consent_version = TERMS_VERSION
        user.research_consent_at = datetime.now(UTC)
    else:
        user.research_consent_version = None
        user.research_consent_at = None
    action = "consent.research.granted" if body.granted else "consent.research.withdrawn"
    audit.record(session, action, org_id=None, actor_user_id=user.id)
    session.commit()
    return Response(status_code=204)


@router.get(
    "/me/export",
    response_class=Response,
    responses={
        200: {
            "content": {"application/zip": {}},
            "description": "ZIP with all originals, data.json and an explanation (DE/EN)",
        },
        **error_responses(401, 403, 413),
    },
)
def export_my_data(
    request: Request,
    user: Annotated[User, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    """Everything Belegfluss stores about the user, as a download (GDPR Art. 15 and 20)."""
    collected = account.collect_export(session, user)
    if len(collected.files) > MAX_DOCUMENTS or collected.total_bytes > MAX_BYTES:
        raise AppError(
            413,
            "account_export.too_large",
            "Too much for one download: please write to us, and we'll send it in parts.",
        )
    store: BlobStore = request.app.state.blob_store
    content = account.build_zip(collected, store.read)
    audit.record(session, "account.exported", org_id=None, actor_user_id=user.id)
    session.commit()
    filename = f"belegfluss-my-data-{date.today().isoformat()}.zip"
    return Response(
        content,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/me", status_code=204, responses=error_responses(401, 403, 422))
def delete_my_account(
    body: DeleteAccountIn,
    request: Request,
    user: Annotated[User, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    """Delete the account and everything in it, at once and for good (GDPR Art. 17). Files go right
    after the database rows; whatever is left (an error, a parallel upload) the sweep removes."""
    org_ids = account.delete_account(session, user)
    session.commit()
    store: BlobStore = request.app.state.blob_store
    for org_id in org_ids:
        try:
            store.delete_prefix(BlobStore.org_prefix(org_id))
        except AzureError as exc:
            logger.warning("account deleted; files left for the sweep (%s)", type(exc).__name__)
    return Response(status_code=204)
