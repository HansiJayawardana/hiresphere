"""User persistence — SQLite (local) or DynamoDB (AWS)."""
import json
import os
import sqlite3
import uuid
import datetime

import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "shared"))
from config import USE_DYNAMODB
from db import db_file

DB = db_file(os.path.dirname(__file__), "users.db")
TABLE = "users"


def _use_ddb():
    return USE_DYNAMODB


def _ddb():
    import dynamo_client as ddb

    return ddb


def init_db():
    if _use_ddb():
        return
    with _sqlite() as c:
        c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
            role TEXT NOT NULL, full_name TEXT, bio TEXT DEFAULT '', domain TEXT DEFAULT '',
            interview_types TEXT DEFAULT '[]', experience_level TEXT DEFAULT 'Senior',
            specialization_badges TEXT DEFAULT '[]', experience_yrs INTEGER DEFAULT 0,
            hourly_rate REAL DEFAULT 0.0, rating REAL DEFAULT 0.0, rating_count INTEGER DEFAULT 0,
            is_verified INTEGER DEFAULT 0, created_at TEXT NOT NULL
        )""")
        for col, typedef in (
            ("interview_types", "TEXT DEFAULT '[]'"),
            ("experience_level", "TEXT DEFAULT 'Senior'"),
            ("specialization_badges", "TEXT DEFAULT '[]'"),
            ("is_verified", "INTEGER DEFAULT 0"),
        ):
            try:
                c.execute(f"ALTER TABLE users ADD COLUMN {col} {typedef}")
            except sqlite3.OperationalError:
                pass
        c.execute("UPDATE users SET is_verified=1 WHERE role='interviewer' AND (is_verified IS NULL OR is_verified=0)")


def _sqlite():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def _normalize(d: dict) -> dict:
    if not d:
        return d
    out = dict(d)
    for jf in ("interview_types", "specialization_badges"):
        if jf in out and isinstance(out[jf], str):
            try:
                out[jf] = json.loads(out[jf])
            except json.JSONDecodeError:
                out[jf] = []
    if "is_verified" in out:
        out["is_verified"] = bool(out.get("is_verified"))
    return out


def row_to_dict(row, include_private=False):
    if _use_ddb():
        d = _normalize(row)
    else:
        d = _normalize(dict(row))
    uid = d.get("id") or d.get("pk")
    if uid is not None:
        d["id"] = str(uid)
    if not include_private:
        d.pop("email", None)
    d.pop("password_hash", None)
    return d


def get_by_id(uid: str):
    if _use_ddb():
        item = _ddb().get(TABLE, uid)
        return _normalize(item) if item else None
    with _sqlite() as c:
        row = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        return dict(row) if row else None


def get_by_email(email: str):
    if _use_ddb():
        for item in _ddb().scan(TABLE):
            if item.get("email") == email:
                return _normalize(item)
        return None
    with _sqlite() as c:
        row = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        return dict(row) if row else None


def create_user(data: dict, password_hash: str) -> dict:
    uid = str(data.get("id") or uuid.uuid4())
    now = datetime.datetime.utcnow().isoformat()
    verified = 1 if data.get("role") == "interviewer" else 0
    record = {
        "pk": uid,
        "id": uid,
        "email": data["email"],
        "password_hash": password_hash,
        "role": data["role"],
        "full_name": data["full_name"],
        "bio": data.get("bio", ""),
        "domain": data.get("domain", ""),
        "interview_types": data.get("interview_types", []),
        "experience_level": data.get("experience_level", "Senior"),
        "specialization_badges": data.get("specialization_badges", []),
        "experience_yrs": int(data.get("experience_yrs", 0)),
        "hourly_rate": float(data.get("hourly_rate", 0)),
        "rating": 0.0,
        "rating_count": 0,
        "is_verified": verified,
        "created_at": now,
    }
    if _use_ddb():
        item = {**record}
        item["interview_types"] = json.dumps(record["interview_types"])
        item["specialization_badges"] = json.dumps(record["specialization_badges"])
        _ddb().put(TABLE, item)
        return _normalize(record)
    itypes = json.dumps(record["interview_types"])
    badges = json.dumps(record["specialization_badges"])
    with _sqlite() as c:
        c.execute(
            """INSERT INTO users
            (id,email,password_hash,role,full_name,bio,domain,interview_types,experience_level,
             specialization_badges,experience_yrs,hourly_rate,rating,rating_count,is_verified,created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                uid,
                data["email"],
                password_hash,
                data["role"],
                data["full_name"],
                record["bio"],
                record["domain"],
                itypes,
                record["experience_level"],
                badges,
                record["experience_yrs"],
                record["hourly_rate"],
                0.0,
                0,
                verified,
                now,
            ),
        )
    return get_by_id(uid)


def update_user(uid: str, fields: dict) -> dict | None:
    user = get_by_id(uid)
    if not user:
        return None
    for k, v in fields.items():
        if k in ("interview_types", "specialization_badges") and isinstance(v, list):
            user[k] = v
        else:
            user[k] = v
    if _use_ddb():
        item = {**user, "pk": uid}
        item["interview_types"] = json.dumps(user.get("interview_types", []))
        item["specialization_badges"] = json.dumps(user.get("specialization_badges", []))
        item["is_verified"] = int(user.get("is_verified", 0))
        _ddb().put(TABLE, item)
        return _normalize(user)
    sets, vals = [], []
    for k, v in fields.items():
        if k in ("interview_types", "specialization_badges"):
            v = json.dumps(v)
        sets.append(f"{k}=?")
        vals.append(v)
    vals.append(uid)
    with _sqlite() as c:
        c.execute(f"UPDATE users SET {', '.join(sets)} WHERE id=?", vals)
    return get_by_id(uid)


def _match_interviewer(u, filters: dict) -> bool:
    if filters.get("verified_only") and not u.get("is_verified"):
        return False
    if v := filters.get("domain"):
        ud = (u.get("domain") or "").strip().lower()
        if ud != v.strip().lower() and v.strip().lower() not in ud:
            return False
    if v := filters.get("interview_type"):
        it = u.get("interview_types") or []
        if isinstance(it, str):
            it = json.loads(it) if it.startswith("[") else [it]
        if not any(v in str(x) for x in it) and v not in json.dumps(u.get("interview_types", "")):
            return False
    if v := filters.get("experience_level"):
        if u.get("experience_level") != v:
            return False
    if v := filters.get("min_experience"):
        if int(u.get("experience_yrs", 0)) < int(v):
            return False
    if v := filters.get("max_rate"):
        if float(u.get("hourly_rate", 0)) > float(v):
            return False
    if v := filters.get("min_rating"):
        if float(u.get("rating", 0)) < float(v):
            return False
    if v := filters.get("badge"):
        badges = u.get("specialization_badges") or []
        if v not in json.dumps(badges):
            return False
    return True


def merge_interviewers_with_open_slots(rows: list, filters: dict) -> list:
    """Include interviewers who published slots (booking DB) even if user row was missing from search."""
    import requests
    from config import BOOKING_SERVICE_URL

    try:
        r = requests.get(
            f"{BOOKING_SERVICE_URL}/internal/interviewers-with-slots",
            timeout=5,
        )
        if not r.ok:
            return rows
        slot_ids = r.json().get("interviewer_ids") or []
    except Exception:
        return rows

    seen = {str(u.get("id")) for u in rows}
    for iid in slot_ids:
        iid = str(iid)
        if iid in seen:
            continue
        u = get_by_id(iid)
        if not u or u.get("role") != "interviewer":
            continue
        if _match_interviewer(u, filters):
            rows.append(u)
            seen.add(iid)
    return rows


def search_interviewers(filters: dict, page: int, per_page: int):
    if _use_ddb():
        rows = [
            _normalize(u)
            for u in _ddb().scan(TABLE)
            if u.get("role") == "interviewer"
        ]
    else:
        with _sqlite() as c:
            rows = [dict(r) for r in c.execute("SELECT * FROM users WHERE role='interviewer'").fetchall()]
        rows = [_normalize(r) for r in rows]

    rows = merge_interviewers_with_open_slots(rows, filters)

    filtered = [u for u in rows if _match_interviewer(u, filters)]
    filtered.sort(key=lambda x: float(x.get("rating", 0)), reverse=True)
    total = len(filtered)
    start = (page - 1) * per_page
    return filtered[start : start + per_page], total


def update_rating(uid: str, score: float):
    user = get_by_id(uid)
    if not user:
        return None
    nc = int(user.get("rating_count", 0)) + 1
    nr = round((float(user.get("rating", 0)) * int(user.get("rating_count", 0)) + score) / nc, 2)
    return update_user(uid, {"rating": nr, "rating_count": nc})
