"""Response models (the API contract, exported to the web app as OpenAPI, see ADR-0011)."""

import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from belegfluss.models import DocumentStatus, Role
from belegfluss.reading import InvoiceModel


class OrganizationOut(BaseModel):
    id: uuid.UUID
    name: str
    role: Role


class MeOut(BaseModel):
    user_id: uuid.UUID
    organizations: list[OrganizationOut]
    terms_version: str  # the current version (legal.py); the web app shows the texts of this date
    terms_accepted: bool  # accepted the current version; organisation routes need it
    research_consent: bool  # optional: documents and corrections may be used to measure accuracy


class TermsIn(BaseModel):
    version: str  # must be the current version: the user saw exactly that text


class ResearchConsentIn(BaseModel):
    granted: bool
    version: str  # the text version the user saw; must be the current one


class DeleteAccountIn(BaseModel):
    confirm: Literal["DELETE"]  # guards against an accidental call; the web app asks the person


class InvoiceSummary(BaseModel):
    """What the list shows about a read invoice."""

    number: str | None
    issue_date: date | None
    seller_name: str | None
    currency: str | None
    gross_total: Decimal | None


class FindingCounts(BaseModel):
    error: int = 0
    warning: int = 0
    info: int = 0


class DocumentOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    original_filename: str
    media_type: str
    size_bytes: int
    sha256: str
    source: Literal["upload", "email"]
    status: DocumentStatus
    failure_reason: str | None = None
    created_at: datetime
    approved_at: datetime | None = None
    summary: InvoiceSummary | None = None
    finding_counts: FindingCounts = FindingCounts()


class InvoiceOut(BaseModel):
    """A read invoice and which code and validator produced the result."""

    source: Literal["xml", "zugferd", "ai"]
    syntax: Literal["ubl-invoice", "ubl-creditnote", "cii"] | None
    specification_id: str | None
    validation_outcome: Literal["accepted", "rejected", "not_processable", "no_scenario"] | None
    validator_engine: str | None
    validator_config: str | None
    validator_scenario: str | None
    pipeline_version: str
    ai_model: str | None = None
    ai_input_tokens: int | None = None
    ai_output_tokens: int | None = None
    model: InvoiceModel


class FindingOut(BaseModel):
    id: uuid.UUID
    origin: Literal["kosit", "belegfluss"]
    code: str
    severity: Literal["error", "warning", "info"]
    message: (
        str | None
    )  # official rule text (validator findings); our codes are translated in the web app
    location: str | None
    business_terms: list[str]
    params: dict[str, str]


class FieldReviewOut(BaseModel):
    """One correction a person made to an AI-read field."""

    field: str
    before: str | None
    after: str | None
    at: datetime


class DocumentDetailOut(BaseModel):
    document: DocumentOut
    invoice: InvoiceOut | None
    findings: list[FindingOut]
    reviews: list[FieldReviewOut] = []


class ApproveIn(BaseModel):
    acknowledge_errors: bool = False  # required when error findings are still open


class UploadResult(BaseModel):
    document: DocumentOut
    duplicate: bool


class InboundEmailOut(BaseModel):
    """One received email: when, and what became of its attachments. Nothing about its content."""

    received_at: datetime
    accepted: int
    duplicates: int
    rejected: int


class InboundStatusOut(BaseModel):
    """The organisation's email inbox. The address itself is shown only when it is issued."""

    available: bool  # false until the mail domain is configured
    enabled: bool
    created_at: datetime | None
    rotated_at: datetime | None
    recent: list[InboundEmailOut]  # the last 10 emails, newest first


class InboundAddressOut(BaseModel):
    address: str  # <token>@<domain>; shown once, only a hash is stored


class InboundResult(BaseModel):
    """What became of one attachment that n8n handed over (ADR-0031)."""

    result: Literal["accepted", "duplicate", "rejected", "recorded"]
    reason: str | None = None  # the error code when rejected
    document_id: uuid.UUID | None = None


# An address as people type it: one @, a dot in the domain, no spaces. Deliverability is proven
# by the confirmation link, not by stricter syntax rules.
ADDRESS = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class EmailAddressIn(BaseModel):
    """An address for emails from Belegfluss (M6b, ADR-0032); it gets a confirmation link."""

    address: str = Field(max_length=254)
    language: Literal["de", "en"] = "de"

    @field_validator("address")
    @classmethod
    def plausible(cls, value: str) -> str:
        value = value.strip()
        if not ADDRESS.match(value):
            raise ValueError("not an email address")
        return value


class EmailRecipientOut(BaseModel):
    address: str
    language: Literal["de", "en"]
    confirmed: bool
    requested_at: datetime
    confirmed_at: datetime | None


class ExportLinkOut(BaseModel):
    period_start: date
    period_end: date
    sent_at: datetime | None
    expires_at: datetime
    downloads: int
    revoked: bool


class EmailStatusOut(BaseModel):
    """Settings → Email notifications and Accountant. `notes` is the signed-in member's own."""

    available: bool
    notes: EmailRecipientOut | None
    accountant: EmailRecipientOut | None
    last_link: ExportLinkOut | None


class TokenIn(BaseModel):
    """A token from a link in an email: sent in the body, never in the URL."""

    token: str = Field(min_length=16, max_length=64)


class ExportLinkInfoOut(BaseModel):
    organization: str
    period_start: date
    period_end: date
    documents: int
    expires_at: datetime


class HealthOut(BaseModel):
    status: Literal["ok"]


# --- The organisation's settings and record (M9b) ---


class RetentionOut(BaseModel):
    months: int | None  # None: documents are kept until someone deletes them


class RetentionIn(BaseModel):
    months: Literal[3, 6, 12, 24] | None


class ActivityEventOut(BaseModel):
    action: str  # e.g. "document.deleted"; the web app names it
    at: datetime
    actor: Literal["you", "member", "system"]
    target_id: uuid.UUID | None


class ActivityOut(BaseModel):
    events: list[ActivityEventOut]
    next_before: datetime | None  # pass as `before` for the next page; None: no more
