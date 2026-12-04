# database.py — the SQLAlchemy engine and session setup shared by every feature.

import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

# DATABASE_URL is only required once a feature actually talks to PostgreSQL
# (the health check does not need it), so we create the engine lazily.
# Small pool, pre-ping and recycle keep Cloud Run instances from exhausting
# the connections of a small Cloud SQL instance (and survive idle drops).
engine = (
    create_engine(DATABASE_URL, pool_size=3, max_overflow=2, pool_pre_ping=True, pool_recycle=1800)
    if DATABASE_URL
    else None
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine) if engine else None


def get_db():
    """FastAPI dependency that yields a database session and closes it after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
