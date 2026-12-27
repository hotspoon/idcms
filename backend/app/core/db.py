from sqlite3 import Connection as SQLiteConnection

from sqlalchemy import URL, Engine, create_engine, event, text
from sqlalchemy.pool import NullPool

from app.core.config import PROJECT_ROOT, Settings


def build_engine(settings: Settings, *, allow_create: bool = False) -> Engine:
    """Open the chosen offline store; only an explicit migration may create a file."""
    if settings.database_url == "sqlite+pysqlite:///:memory:":
        url = URL.create("sqlite+pysqlite", database=":memory:")
    else:
        path = PROJECT_ROOT / "data" / "idcms.sqlite"
        if path.resolve() != path:
            raise ValueError("Offline database path must not contain symlinks")
        if allow_create:
            path.parent.mkdir(exist_ok=True)
        url = URL.create(
            "sqlite+pysqlite",
            database=path.as_uri(),
            query={"mode": "rwc" if allow_create else "rw", "uri": "true"},
        )

    engine = create_engine(url, poolclass=NullPool, hide_parameters=True)

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection: SQLiteConnection, _record: object) -> None:
        cursor = connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()

    return engine


def check_database(engine: Engine, *, required_revision: str | None = None) -> bool:
    with engine.connect() as connection:
        if connection.execute(text("SELECT 1")).scalar_one() != 1:
            return False
        if required_revision is not None:
            return (
                connection.execute(
                    text("SELECT version_num FROM alembic_version")
                ).scalar_one_or_none()
                == required_revision
            )
        return True
