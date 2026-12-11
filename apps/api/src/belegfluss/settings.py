"""Configuration from environment variables (prefix BELEGFLUSS_). Documented in /.env.example."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BELEGFLUSS_", extra="ignore")

    database_url: str = "postgresql+psycopg://belegfluss:belegfluss-dev@localhost:5432/belegfluss"
    # Azure (ADR-0021): the URL has no password; each connection signs in with a Microsoft Entra
    # token of the Managed Identity (the user name is the identity's database role).
    database_entra_auth: bool = False

    # Blob (originals) and Queue (processing jobs) in one storage account. Locally: Azurite and its
    # connection string. In Azure: the account name, and the Managed Identity signs in (no key).
    storage_connection_string: str = "UseDevelopmentStorage=true"
    storage_account: str = ""
    blob_container: str = "documents"
    queue_name: str = "documents"

    # Values from the tenant's OpenID discovery document
    # (https://<subdomain>.ciamlogin.com/<tenant-id>/v2.0/.well-known/openid-configuration).
    auth_issuer: str = ""
    auth_jwks_url: str = ""
    auth_audience: str = ""  # the API's application (client) ID
    auth_required_scope: str = "access_as_user"

    cors_origins: list[str] = ["http://localhost:3000"]
    # The interactive docs and the schema (/docs, /openapi.json). Off unless switched on: Compose
    # switches them on locally; in Azure they stay off (M9a, ZAP). The web app's typed client is
    # generated from a committed copy of the schema, not from a running API.
    api_docs: bool = False
    max_upload_bytes: int = 20 * 1024 * 1024
    max_pdf_pages: int = 50

    # Official KoSIT validator daemon on the internal network (ADR-0005). The configuration version
    # is stored with every result. It must match services/validator/Dockerfile (checked by a test).
    validator_url: str = "http://localhost:8081"
    validator_config: str = "xrechnung-3.0.2-2026-08-31"

    # AI reading of plain PDFs and photos (ADR-0016). Empty endpoint = off (Compose default, CI).
    # Keyless: the worker signs in with Microsoft Entra ID (az login locally, Managed Identity
    # in M4).
    openai_endpoint: str = ""  # https://<resource>.openai.azure.com
    openai_deployment: str = "gpt-5.4-mini"
    ai_max_pages: int = 3
    ai_reasoning_effort: str = "low"

    # Invoices by email (M6a, ADR-0031). Empty domain = the feature is unavailable (no address can
    # be issued). The two keys come from Key Vault in Azure; empty = every request is refused.
    inbound_mail_domain: str = ""  # e.g. in.example.de: addresses are <token>@<domain>
    automation_api_key: str = ""  # bearer key of the n8n workflows, only for /automation/*
    mailgun_signing_key: str = ""  # Mailgun's account-wide "HTTP webhook signing key"
    inbound_daily_limit_per_org: int = 30  # new documents by email per organisation per 24 h
    inbound_daily_limit_total: int = 100  # and across all organisations (AI cost guard)

    # Email out (M6b, ADR-0032). Empty kind = off: Settings hides the sections. "acs" sends with
    # Azure Communication Services as the Managed Identity (keyless); "folder" writes .eml files
    # to email_folder (local development).
    email_sender_kind: str = ""
    email_endpoint: str = ""  # https://<resource>.<geo>.communication.azure.com
    email_sender_address: str = ""  # DoNotReply@<guid>.azurecomm.net until the domain (M10)
    email_folder: str = ".local-mail"
    web_url: str = "http://localhost:3000"  # the links in emails point here
