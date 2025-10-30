# app/db.py
import os
from sqlalchemy import create_engine, text

_engine = None

def get_engine():
    """
    Singleton SQLAlchemy engine built from DATABASE_URL in .env
    Example: postgresql://catiefuentes:Password1!@localhost:5432/closet_ai
    """
    global _engine
    if _engine is None:
        url = os.getenv("DATABASE_URL")
        if not url:
            raise RuntimeError("DATABASE_URL is not set. Put it in your .env file.")
        _engine = create_engine(url, pool_pre_ping=True)
    return _engine

def init_db():
    """
    Lightweight connectivity check. Raises if DB not reachable.
    """
    eng = get_engine()
    with eng.connect() as conn:
        conn.execute(text("SELECT 1"))
