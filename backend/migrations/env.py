from alembic import context

from app.core.config import Settings
from app.core.db import build_engine
from app.core.models import Base
from app.modules.approvals import models as approval_models  # noqa: F401
from app.modules.audit import models as audit_models  # noqa: F401
from app.modules.cases import history_models  # noqa: F401
from app.modules.cases import models as case_models  # noqa: F401
from app.modules.identity import models  # noqa: F401
from app.modules.ingestion import models as ingestion_models  # noqa: F401
from app.modules.outbox import models as outbox_models  # noqa: F401
from app.modules.ptp import models as ptp_models  # noqa: F401
from app.modules.rules import models as rules_models  # noqa: F401

config = context.config
metadata = Base.metadata


def run_offline() -> None:
    dialect = context.get_x_argument(as_dictionary=True).get("dialect", "sqlite")
    if dialect not in {"sqlite", "mssql"}:
        raise ValueError("Unsupported SQL preview dialect")
    context.configure(dialect_name=dialect, target_metadata=metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        # Tests provide a disposable database connection.
        context.configure(connection=connection, target_metadata=metadata)
        with context.begin_transaction():
            context.run_migrations()
        return

    settings = Settings()
    if settings.database_url == "sqlite+pysqlite:///:memory:":
        raise ValueError("Select the explicit persistent offline URL for migrations")
    allow_create = context.get_x_argument(as_dictionary=True).get("create") == "true"
    engine = build_engine(settings, allow_create=allow_create)
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_offline()
else:
    run_online()
