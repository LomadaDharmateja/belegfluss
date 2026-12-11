"""Alembic environment: uses the app's settings and table definitions."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import Engine, create_engine, text

from belegfluss.db import make_engine
from belegfluss.models import Base
from belegfluss.settings import Settings

config = context.config
if config.config_file_name is not None:
    # Keep loggers that already exist: by default fileConfig switches them off, which silenced the
    # app's own logs (and so the alert on error logs) after migrations ran in the same process.
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _database_url() -> str:
    # Tests pass a URL explicitly; otherwise BELEGFLUSS_DATABASE_URL (or the dev default) is used.
    explicit = config.attributes.get("database_url")
    return str(explicit) if explicit else Settings().database_url


def run_migrations_offline() -> None:
    context.configure(url=_database_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def _engine() -> Engine:
    # Tests pass a URL with a password; in Azure the migrate job signs in with its identity.
    explicit = config.attributes.get("database_url")
    if explicit:
        return create_engine(str(explicit))
    settings = Settings()
    return make_engine(settings.database_url, settings.database_entra_auth)


def run_migrations_online() -> None:
    engine = _engine()
    with engine.connect() as connection:
        # Migrations serve every organisation: a data migration must see all rows under row-level
        # security (ADR-0038). Session-wide, on this connection only.
        connection.execute(text("SELECT set_config('app.scope', 'system', false)"))
        # SQLAlchemy began a transaction for that statement: end it, or Alembic would join it and
        # never commit its own (the whole migration would roll back when the connection closes).
        connection.commit()
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
