"""Optional JSON file fallback for demo without AWS."""
import json
import os
import sqlite3
from pathlib import Path

from config import USE_DYNAMODB

try:
    from dynamo_client import delete as ddb_delete
    from dynamo_client import enabled as ddb_enabled
    from dynamo_client import get as ddb_get
    from dynamo_client import put as ddb_put
    from dynamo_client import scan as ddb_scan
except ImportError:
    ddb_enabled = lambda: False  # type: ignore


def use_dynamo() -> bool:
    return USE_DYNAMODB and ddb_enabled()


def sqlite_connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def row_to_dict(row) -> dict:
    return dict(row) if row else {}
