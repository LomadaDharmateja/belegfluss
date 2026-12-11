"""Database tables. Every table with customer data carries org_id (see ADR-0013)."""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Role(StrEnum):
    OWNER = "owner"
    MEMBER = "member"
    ACCOUNTANT = "accountant"


class DocumentStatus(StrEnum):
    RECEIVED = "received"  # stored, waiting for the worker
    PROCESSING = "processing"
    READY = "ready"  # read and checked, no errors
    NEEDS_REVIEW = "needs_review"  # errors found, or nothing could be read automatically
    FAILED = "failed"  # processing gave up after retries; `failure_reason` says why
    APPROVED = "approved"  # a person approved it; only approved documents are exported


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Delete documents this many months after their upload (M9b, retention.py). None = never.
    retention_months: Mapped[int | None]


class User(Base):
    """A person who signs in. Only identity-provider IDs are stored (data minimisation)."""

    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("idp_tenant_id", "idp_object_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    idp_tenant_id: Mapped[str] = mapped_column(String(64))  # token claim "tid"
    idp_object_id: Mapped[str] = mapped_column(String(64))  # token claim "oid"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # M5b (ADR-0027): which version of the terms the user accepted, and the optional research
    # consent (null = not given). The history of both is in the audit log.
    terms_version: Mapped[str | None] = mapped_column(String(20))
    terms_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    research_consent_version: Mapped[str | None] = mapped_column(String(20))
    research_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SigninDeletion(Base):
    """A deleted user's sign-in account, still to be deleted in the External ID tenant.

    Written when a user deletes their account; the owner's script (scripts/azure/
    signin-deletions.ps1) deletes the account there and then this row (ADR-0027).
    """

    __tablename__ = "signin_deletions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    idp_tenant_id: Mapped[str] = mapped_column(String(64))
    idp_object_id: Mapped[str] = mapped_column(String(64))
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Membership(Base):
    __tablename__ = "memberships"

    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    role: Mapped[str] = mapped_column(String(20))


class Document(Base):
    """An uploaded original file. The bytes live in Blob storage, keyed by SHA-256."""

    __tablename__ = "documents"
    __table_args__ = (UniqueConstraint("org_id", "sha256"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    sha256: Mapped[str] = mapped_column(String(64))
    media_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    original_filename: Mapped[str] = mapped_column(String(255))
    blob_name: Mapped[str] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(String(20), default="upload")
    status: Mapped[str] = mapped_column(String(20), default=DocumentStatus.RECEIVED)
    status_changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    failure_reason: Mapped[str | None] = mapped_column(String(64))  # stable code, not free text
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditEvent(Base):
    """Append-only log of actions. Holds IDs and action names only, never invoice content."""

    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    action: Mapped[str] = mapped_column(String(64))
    target_id: Mapped[uuid.UUID | None]
    # Set in Python as well: then the INSERT needs no RETURNING. RETURNING makes PostgreSQL check
    # the read policy on the new row, and a user may write, but not read, events without an
    # organisation (row-level security, ADR-0038).
    at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), default=lambda: datetime.now(UTC)
    )


class Invoice(Base):
    """What was read from a document (ADR-0015): summary columns + the full model as JSONB.

    Derived data: re-processing replaces it, and `pipeline_version` says which code produced it.
    """

    __tablename__ = "invoices"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), unique=True
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    source: Mapped[str] = mapped_column(String(20))  # xml | zugferd | ai
    syntax: Mapped[str | None] = mapped_column(String(20))  # ubl-invoice | ubl-creditnote | cii
    specification_id: Mapped[str | None] = mapped_column(String(300))  # BT-24
    number: Mapped[str | None] = mapped_column(String(200))  # BT-1
    issue_date: Mapped[date | None] = mapped_column(Date)  # BT-2
    seller_name: Mapped[str | None] = mapped_column(String(300))  # BT-27
    seller_vat_id: Mapped[str | None] = mapped_column(String(50))  # BT-31
    currency: Mapped[str | None] = mapped_column(String(3))  # BT-5
    net_total: Mapped[Decimal | None] = mapped_column(Numeric)  # BT-109
    vat_total: Mapped[Decimal | None] = mapped_column(Numeric)  # BT-110
    gross_total: Mapped[Decimal | None] = mapped_column(Numeric)  # BT-112
    amount_due: Mapped[Decimal | None] = mapped_column(Numeric)  # BT-115
    model: Mapped[dict[str, Any]] = mapped_column(JSONB)
    pipeline_version: Mapped[str] = mapped_column(String(40))
    validation_outcome: Mapped[str | None] = mapped_column(String(20))
    validator_engine: Mapped[str | None] = mapped_column(String(100))
    validator_config: Mapped[str | None] = mapped_column(String(100))
    validator_scenario: Mapped[str | None] = mapped_column(String(200))
    # AI reading (source = ai): which model, and what it cost in tokens and time (ADR-0016).
    ai_model: Mapped[str | None] = mapped_column(String(100))
    ai_input_tokens: Mapped[int | None] = mapped_column(Integer)
    ai_output_tokens: Mapped[int | None] = mapped_column(Integer)
    ai_seconds: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Finding(Base):
    """A problem or hint about a document: from the official validator ("kosit") or our checks."""

    __tablename__ = "findings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    origin: Mapped[str] = mapped_column(String(20))  # kosit | belegfluss
    code: Mapped[str] = mapped_column(String(64))  # e.g. BR-CO-15, BF-VAT-RATE-UNUSUAL
    severity: Mapped[str] = mapped_column(String(10))  # error | warning | info
    message: Mapped[str | None] = mapped_column(Text)  # official rule text (kosit only)
    location: Mapped[str | None] = mapped_column(Text)  # XPath in the source XML
    business_terms: Mapped[list[str]] = mapped_column(ARRAY(String(12)), default=list)
    params: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict)  # values for the message


class FieldReview(Base):
    """One correction of an AI-read field by a person (ADR-0017).

    The values live here, never in the audit log.
    """

    __tablename__ = "field_reviews"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    field: Mapped[str] = mapped_column(String(40))
    before: Mapped[str | None] = mapped_column(Text)
    after: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class InboundAddress(Base):
    """An organisation's email inbox (M6a, ADR-0031); no row = the inbox is off.

    Only the SHA-256 of the address's secret token is stored, so the address can't be read back: it
    is shown once, when it is issued.
    """

    __tablename__ = "inbound_addresses"

    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class InboundEmail(Base):
    """One email received for an organisation: when, and what became of its attachments.

    Never the sender, subject, body or any header; the Message-Id only as a hash (for idempotency).
    """

    __tablename__ = "inbound_emails"
    __table_args__ = (UniqueConstraint("org_id", "message_id_hash"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    message_id_hash: Mapped[str] = mapped_column(String(64))
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    accepted: Mapped[int] = mapped_column(Integer, default=0)
    duplicates: Mapped[int] = mapped_column(Integer, default=0)
    rejected: Mapped[int] = mapped_column(Integer, default=0)


class InboundDelivery(Base):
    """Replay protection: each Mailgun signature token is bound to the first email it came with.

    Mailgun signs only timestamp + token, not the body, so a captured signature must not carry other
    content. Rows older than 2 days are purged (signatures older than 24 h are refused anyway).
    """

    __tablename__ = "inbound_deliveries"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    message_id_hash: Mapped[str] = mapped_column(String(64))
    seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )


class EmailRecipient(Base):
    """Who gets emails from Belegfluss (M6b, ADR-0032): a member's daily note ("notes", user_id
    set), or the organisation's accountant ("accountant", user_id NULL: one per organisation).

    Double opt-in: only the confirmation is sent until `confirmed_at` is set. The address is stored
    as typed, because it is needed to send. The confirmation token is stored only as a hash. The
    stop token is stored as is: every email carries it, and it can only stop emails.
    """

    __tablename__ = "email_recipients"
    __table_args__ = (
        UniqueConstraint("org_id", "kind", "user_id", postgresql_nulls_not_distinct=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20))  # "notes" or "accountant"
    address: Mapped[str] = mapped_column(String(254))
    language: Mapped[str] = mapped_column(String(2))
    confirm_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    confirm_sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    stop_token: Mapped[str] = mapped_column(String(32), unique=True)
    last_note_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ExportLink(Base):
    """The accountant's monthly download link (M6b, ADR-0032): one per organisation and month.

    The token is stored only as a hash. A send that failed is retried with a new token (at most 3
    attempts), so a link that never arrived can't be used either.
    """

    __tablename__ = "export_links"
    __table_args__ = (UniqueConstraint("org_id", "period_start"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    language: Mapped[str] = mapped_column(String(2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    emailed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    downloads: Mapped[int] = mapped_column(Integer, default=0)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
