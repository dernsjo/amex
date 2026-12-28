from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool

from app import models  # noqa: F401  registers tables on Base.metadata
from app.database import Base, make_engine
from app.settings import settings

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata
url = config.get_main_option("sqlalchemy.url") or settings.database_url
# SQLite can't ALTER most things in place; batch mode recreates tables instead.
render_as_batch = url.startswith("sqlite")


def run_migrations_offline() -> None:
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True, render_as_batch=render_as_batch)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = make_engine(url, poolclass=pool.NullPool)
    with connectable.connect() as connection:
        if render_as_batch:
            # Batch mode rebuilds a table by dropping it; with foreign keys enforced,
            # that drop would cascade-delete every row referencing it.
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            connection.commit()  # the PRAGMA opened a transaction; migrations must run in their own
        context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=render_as_batch)
        with context.begin_transaction():
            context.run_migrations()
            if connection.dialect.name == "postgresql":
                _enable_row_level_security(connection)


def _enable_row_level_security(connection) -> None:
    """Supabase serves the public schema over its Data API to anyone holding the
    publishable key. With row level security on and no policies that API reads and
    writes nothing; the backend connects as the tables' owner, which it doesn't bind.
    Run after every migration so new tables are covered too."""
    for table in (*target_metadata.tables, "alembic_version"):
        connection.exec_driver_sql(f'ALTER TABLE IF EXISTS "{table}" ENABLE ROW LEVEL SECURITY')


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
