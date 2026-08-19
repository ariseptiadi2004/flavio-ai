"""Database configuration and session management."""

import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "")

# Try PostgreSQL first; fall back to SQLite automatically
_using_sqlite = False
if DATABASE_URL.startswith("postgresql"):
    try:
        engine = create_engine(DATABASE_URL, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("[OK] Connected to PostgreSQL database.")
    except Exception as exc:
        print(f"[WARN] PostgreSQL unavailable ({exc}). Falling back to SQLite...")
        _using_sqlite = True
else:
    _using_sqlite = True

if _using_sqlite:
    _sqlite_url = "sqlite:///./gofood.db"
    engine = create_engine(_sqlite_url, connect_args={"check_same_thread": False})
    print("[OK] Using SQLite database (gofood.db).")

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """Dependency to get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
