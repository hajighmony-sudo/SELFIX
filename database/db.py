from pathlib import Path

from sqlalchemy import event, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

from .models import Base
from config.settings import settings


os_data_dir = Path(settings.DATA_DIR)
os_sessions_dir = Path(settings.SESSIONS_DIR)
os_data_dir.mkdir(parents=True, exist_ok=True)
os_sessions_dir.mkdir(parents=True, exist_ok=True)

# Create a custom SQLite database directory when DATABASE_URL points outside
# DATA_DIR. In-memory and SQLite URI databases must not be treated as paths.
_database_url = make_url(settings.DATABASE_URL)
_database_path = _database_url.database
if (
    _database_url.get_backend_name() == "sqlite"
    and _database_path
    and _database_path != ":memory:"
    and not _database_path.startswith("file:")
):
    Path(_database_path).expanduser().parent.mkdir(parents=True, exist_ok=True)

_engine_options = {"echo": False, "pool_pre_ping": True}
_is_sqlite = _database_url.get_backend_name() == "sqlite"
if _is_sqlite:
    # The helper and selfbot can access the same SQLite file concurrently.
    _engine_options["connect_args"] = {"timeout": 30}

engine = create_async_engine(settings.DATABASE_URL, **_engine_options)


def _configure_sqlite_connection(dbapi_connection, *, enable_wal: bool) -> None:
    """Apply consistent connection-level SQLite safety and concurrency settings."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=30000")
        if enable_wal:
            # WAL improves reader/writer coexistence for the helper and selfbot.
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
    finally:
        cursor.close()


if _is_sqlite:
    _sqlite_query = dict(_database_url.query or {})
    _sqlite_is_memory = (
        not _database_path
        or _database_path == ":memory:"
        or (
            _database_path.startswith("file:")
            and _sqlite_query.get("mode") == "memory"
        )
    )

    @event.listens_for(engine.sync_engine, "connect")
    def _on_sqlite_connect(dbapi_connection, connection_record):
        _configure_sqlite_connection(
            dbapi_connection,
            enable_wal=not _sqlite_is_memory,
        )


AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def _migrate_existing_schema(sync_conn):
    """Apply small additive migrations after create_all for existing SQLite installs."""
    inspector = inspect(sync_conn)
    if "user_settings" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("user_settings")}
        if "timezone" not in columns:
            sync_conn.execute(text(
                "ALTER TABLE user_settings ADD COLUMN timezone VARCHAR(64) DEFAULT 'Asia/Tehran'"
            ))


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_migrate_existing_schema)


async def get_session() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session
