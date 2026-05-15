"""Minimal SQLite helper — replaces SQLAlchemy for local dev."""
import os
import sqlite3

from config import DATA_DIR


def db_file(service_dir: str, filename: str) -> str:
    base = DATA_DIR or service_dir
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, filename)


def get_db(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn
