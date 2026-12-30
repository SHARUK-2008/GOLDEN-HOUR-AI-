import os
import time
from collections.abc import Generator

from dotenv import load_dotenv
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker

load_dotenv()


def get_database_url() -> str:
    """Read and normalize DATABASE_URL from environment variables."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL environment variable is not set. "
            "Add it to GoldenHour_AI/backend/.env for local development or in Render environment settings."
        )
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)
    return database_url


DATABASE_URL = get_database_url()

_IS_SQLITE = DATABASE_URL.startswith("sqlite")
engine_kwargs: dict = {"pool_pre_ping": _IS_SQLITE}
if _IS_SQLITE:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs["pool_size"] = 5
    engine_kwargs["max_overflow"] = 5
    engine_kwargs["pool_recycle"] = 300

engine = create_engine(
    DATABASE_URL,
    **engine_kwargs,
)

# For remote PostgreSQL, avoid paying a synchronous SELECT 1 (~450ms) on every
# active request checkout; only ping connections that have been idle > 45s.
if not _IS_SQLITE:
    @event.listens_for(engine, "checkin")
    def _mark_idle_time(dbapi_conn, conn_record) -> None:
        conn_record.info["last_checkin"] = time.monotonic()

    @event.listens_for(engine, "checkout")
    def _ping_if_stale(dbapi_conn, conn_record, conn_proxy) -> None:
        last_ci = conn_record.info.get("last_checkin")
        if last_ci is None or (time.monotonic() - last_ci) > 45.0:
            cursor = dbapi_conn.cursor()
            try:
                cursor.execute("SELECT 1")
            except Exception:
                from sqlalchemy.exc import DisconnectedError
                raise DisconnectedError()
            finally:
                cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """Provide a transactional SQLAlchemy database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection() -> bool:
    """Verify PostgreSQL connectivity with a lightweight query."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return True
