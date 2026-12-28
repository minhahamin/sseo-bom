import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

URL = os.getenv("DATABASE_URL") or f"sqlite:///{Path(__file__).resolve().parent.parent / 'sseobom.db'}"
SQLITE = URL.startswith("sqlite")
engine = create_engine(URL, connect_args={"check_same_thread": False, "timeout": 30} if SQLITE else {})
SessionLocal = sessionmaker(engine, expire_on_commit=False)

if SQLITE:
    @event.listens_for(engine, "connect")
    def _pragmas(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db
