"""Row-level security (ADR-0038): the database itself refuses another organisation's rows, and
refuses everything when a process forgets to say whom it serves.

These tests connect as the app's role, which owns the tables like the app identity in Azure and is
no superuser (conftest): FORCE ROW LEVEL SECURITY is what is being tested.
"""

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, delete, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from belegfluss.db import scope_to_orgs, scope_to_system
from belegfluss.models import AuditEvent, Document, Organization


@pytest.fixture
def factory(migrated_db: str) -> Iterator[sessionmaker[Session]]:
    # One pooled connection, so consecutive sessions reuse it (the leak test below needs that).
    engine = create_engine(migrated_db, pool_size=1, max_overflow=0)
    yield sessionmaker(engine, expire_on_commit=False)
    engine.dispose()


def _document(org_id: uuid.UUID) -> Document:
    return Document(
        org_id=org_id,
        sha256=uuid.uuid4().hex * 2,
        media_type="application/pdf",
        size_bytes=1,
        original_filename="a.pdf",
        blob_name="x",
    )


@pytest.fixture
def two_orgs(factory: sessionmaker[Session]) -> Iterator[tuple[uuid.UUID, uuid.UUID]]:
    """Organisations A and B with one document each, written with the system scope."""
    with factory() as session:
        scope_to_system(session)
        a, b = Organization(name="A"), Organization(name="B")
        session.add_all([a, b])
        session.flush()
        session.add_all([_document(a.id), _document(b.id)])
        session.commit()
        ids = (a.id, b.id)
    yield ids
    with factory() as session:
        scope_to_system(session)
        session.execute(delete(Organization).where(Organization.id.in_(ids)))  # cascades
        session.commit()


def _visible_orgs(session: Session) -> set[uuid.UUID]:
    return set(session.scalars(select(Document.org_id)))


def test_the_tests_run_as_the_table_owner_without_superuser_rights(
    factory: sessionmaker[Session],
) -> None:
    with factory() as session:
        superuser, bypass = session.execute(
            text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
        ).one()
        owns_documents = session.scalar(
            text("SELECT tableowner = current_user FROM pg_tables WHERE tablename = 'documents'")
        )
    assert (superuser, bypass, owns_documents) == (False, False, True)


def test_without_a_scope_nothing_is_visible(
    factory: sessionmaker[Session], two_orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    with factory() as session:
        assert _visible_orgs(session) == set()


def test_an_organisations_scope_sees_only_its_own_rows(
    factory: sessionmaker[Session], two_orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    a, _ = two_orgs
    with factory() as session:
        scope_to_orgs(session, [a])
        assert _visible_orgs(session) == {a}


def test_the_system_scope_sees_every_organisation(
    factory: sessionmaker[Session], two_orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    with factory() as session:
        scope_to_system(session)
        assert set(two_orgs) <= _visible_orgs(session)


def test_writing_into_another_organisation_is_refused(
    factory: sessionmaker[Session], two_orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    a, b = two_orgs
    with factory() as session:
        scope_to_orgs(session, [a])
        session.add(_document(b))
        with pytest.raises(DBAPIError, match="row-level security"):
            session.flush()


def test_without_a_scope_nothing_can_be_written(
    factory: sessionmaker[Session], two_orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    a, _ = two_orgs
    with factory() as session:
        session.add(_document(a))
        with pytest.raises(DBAPIError, match="row-level security"):
            session.flush()


def test_the_scope_lasts_for_the_session_but_not_into_the_next_one(
    factory: sessionmaker[Session], two_orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    a, _ = two_orgs
    with factory() as session:
        scope_to_orgs(session, [a])
        session.commit()  # the next query runs in a new transaction
        assert _visible_orgs(session) == {a}
    with factory() as session:  # the same pooled connection (pool_size 1)
        assert _visible_orgs(session) == set()


def test_events_without_an_organisation_are_written_but_only_the_system_reads_them(
    factory: sessionmaker[Session], two_orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    a, _ = two_orgs
    event_id = uuid.uuid4()
    event = select(AuditEvent.id).where(AuditEvent.id == event_id)
    with factory() as session:
        scope_to_orgs(session, [a])
        session.add(AuditEvent(id=event_id, org_id=None, actor_user_id=None, action="user.created"))
        session.commit()
        assert session.scalars(event).first() is None
    with factory() as session:
        scope_to_system(session)
        assert session.scalars(event).first() == event_id
        session.execute(delete(AuditEvent).where(AuditEvent.id == event_id))
        session.commit()


def test_every_table_with_an_organisation_has_forced_row_level_security(
    factory: sessionmaker[Session],
) -> None:
    with factory() as session:
        rows = session.execute(
            text(
                "SELECT c.relname, c.relrowsecurity AND c.relforcerowsecurity"
                " FROM pg_class AS c JOIN pg_attribute AS a ON a.attrelid = c.oid"
                " WHERE a.attname = 'org_id' AND c.relkind = 'r'"
                " AND c.relnamespace = 'public'::regnamespace"
            )
        ).all()
    unprotected = {name for name, protected in rows if not protected}
    # memberships is what the API reads to find a user's organisations (ADR-0038).
    assert unprotected == {"memberships"}
