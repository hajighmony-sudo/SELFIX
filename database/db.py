from pathlib import Path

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
if _database_url.get_backend_name() == "sqlite":
    # The helper and selfbot can access the same SQLite file concurrently.
    _engine_options["connect_args"] = {"timeout": 30}

engine = create_async_engine(settings.DATABASE_URL, **_engine_options)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session
