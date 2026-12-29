import os
from contextlib import contextmanager
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DEFAULT_DB = Path(__file__).resolve().parent.parent / "returnless.db"
HOSTED_DATABASE_URL = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")
DATABASE_URL = HOSTED_DATABASE_URL or f"sqlite:///{DEFAULT_DB.as_posix()}"
if os.getenv("VERCEL") == "1" and not HOSTED_DATABASE_URL:
    raise RuntimeError("Set DATABASE_URL to a persistent PostgreSQL database on Vercel.")
if os.getenv("VERCEL") == "1" and DATABASE_URL.startswith("sqlite"):
    raise RuntimeError("Use PostgreSQL for persistent storage on Vercel.")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len("postgres://"):]
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len("postgresql://"):]
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@contextmanager
def schema_lock():
    """Serialize startup schema changes across PostgreSQL instances."""
    if engine.dialect.name == "postgresql":
        with engine.begin() as connection:
            connection.execute(text("SELECT pg_advisory_xact_lock(739104281)"))
            yield
    else:
        yield

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
