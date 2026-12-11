"""Database engine, per-request sessions (sync SQLAlchemy, ADR-0012) and their row-level security
scope (ADR-0038)."""

import uuid
from collections.abc import Callable, Iterable, Iterator
from typing import Any

from azure.core.credentials import TokenCredential
from fastapi import Request
from sqlalchemy import Connection, Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from belegfluss.identity import azure_credential

# Azure Database for PostgreSQL accepts Microsoft Entra access tokens for this resource as password.
POSTGRES_TOKEN_SCOPE = "https://ossrdbms-aad.database.windows.net/.default"  # noqa: S105
# Tokens are checked when a connection opens; renewing pooled connections well within a token's
# lifetime (about an hour) keeps that true for long-running processes as well.
ENTRA_POOL_RECYCLE_SECONDS = 30 * 60


def make_engine(
    database_url: str, entra_auth: bool = False, credential: TokenCredential | None = None
) -> Engine:
    """Locally the URL holds the password. With `entra_auth` (Azure, ADR-0021) it holds none, and
    every new connection gets a fresh token from the Managed Identity instead."""
    if not entra_auth:
        return create_engine(database_url, pool_pre_ping=True)
    engine = create_engine(
        database_url, pool_pre_ping=True, pool_recycle=ENTRA_POOL_RECYCLE_SECONDS
    )
    event.listen(engine, "do_connect", _token_as_password(credential or azure_credential()))
    return engine


def _token_as_password(credential: TokenCredential) -> Callable[..., None]:
    def set_password(_dialect: Any, _record: Any, _args: Any, params: dict[str, Any]) -> None:
        params["password"] = credential.get_token(POSTGRES_TOKEN_SCOPE).token

    return set_password


def make_session_factory(
    database_url: str, entra_auth: bool = False, *, system: bool = False
) -> tuple[Engine, sessionmaker[Session]]:
    """`system` for processes that serve every organisation (worker, jobs): their sessions see all
    rows. The API's sessions start with no scope and see nothing until the request sets one."""
    engine = make_engine(database_url, entra_auth)
    info = {SCOPE_KEY: (SYSTEM, "")} if system else {}
    return engine, sessionmaker(engine, expire_on_commit=False, info=info)


def get_session(request: Request) -> Iterator[Session]:
    """One session per request. Routes commit explicitly; anything uncommitted is rolled back.
    It sees no organisation's data until `scope_to_orgs` (the signed-in user) runs."""
    factory: sessionmaker[Session] = request.app.state.session_factory
    with factory() as session:
        yield session


def get_system_session(request: Request) -> Iterator[Session]:
    """For routes whose token or key is the authorisation (/public, /automation): they look up a
    row before they know its organisation."""
    for session in get_session(request):
        scope_to_system(session)
        yield session


# --- Row-level security (ADR-0038) ---
#
# The database sees two settings per transaction: app.scope ("system" or "orgs") and app.org_ids
# (comma-separated). The policies let a row through only for the system scope or a listed
# organisation; with nothing set, nothing is visible or writable. The settings are transaction-local
# (set_config(..., true)), so a pooled connection never carries them into the next request, and
# `after_begin` applies the session's scope again at the start of every transaction.

SCOPE_KEY = "belegfluss.rls_scope"
SYSTEM = "system"
ORGS = "orgs"
_APPLY_SCOPE = text(
    "SELECT set_config('app.scope', :scope, true), set_config('app.org_ids', :org_ids, true)"
)


def scope_to_orgs(session: Session, org_ids: Iterable[uuid.UUID]) -> None:
    """This session may see and write these organisations' rows (and nothing else)."""
    _set_scope(session, (ORGS, ",".join(sorted(str(org_id) for org_id in org_ids))))


def scope_to_system(session: Session) -> None:
    """This session serves every organisation: the worker, the jobs, token routes."""
    _set_scope(session, (SYSTEM, ""))


def _set_scope(session: Session, scope: tuple[str, str]) -> None:
    session.info[SCOPE_KEY] = scope
    if session.in_transaction():  # `after_begin` has already run for this transaction
        _apply(session.connection(), scope)


def _apply(connection: Connection, scope: tuple[str, str]) -> None:
    connection.execute(_APPLY_SCOPE, {"scope": scope[0], "org_ids": scope[1]})


@event.listens_for(Session, "after_begin")
def _apply_scope_at_begin(session: Session, _transaction: Any, connection: Connection) -> None:
    scope = session.info.get(SCOPE_KEY)
    if scope is not None:
        _apply(connection, scope)
