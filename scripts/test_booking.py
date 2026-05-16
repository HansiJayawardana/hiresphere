"""Quick booking API test — run: python scripts/test_booking.py"""
import datetime
import os
import sqlite3
import sys

import jwt
import requests

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "shared"))
SECRET = os.getenv("JWT_SECRET", "hiresphere-dev-secret")


def token_for(user_id, email, role):
    return jwt.encode(
        {
            "sub": user_id,
            "email": email,
            "role": role,
            "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=24),
        },
        SECRET,
        algorithm="HS256",
    )


def main():
    bdb = os.path.join(ROOT, "booking-service", "bookings.db")
    udb = os.path.join(ROOT, "user-service", "users.db")
    c = sqlite3.connect(bdb)
    c.row_factory = sqlite3.Row
    slot = c.execute(
        "SELECT * FROM availability_slots WHERE is_booked=0 ORDER BY start_time LIMIT 1"
    ).fetchone()
    cols = [r[1] for r in c.execute("PRAGMA table_info(bookings)").fetchall()]
    c.close()
    print("bookings columns:", cols)
    if not slot:
        print("No free slots — add one in Interviewer panel first.")
        return
    uc = sqlite3.connect(udb)
    uc.row_factory = sqlite3.Row
    cand = uc.execute(
        "SELECT id, email FROM users WHERE role='candidate' LIMIT 1"
    ).fetchone()
    uc.close()
    if not cand:
        print("No candidate user in DB.")
        return
    tok = token_for(cand["id"], cand["email"], "candidate")
    for base in ("http://localhost:8002", "http://localhost:8080/api"):
        url = f"{base}/bookings"
        r = requests.post(
            url,
            headers={"Authorization": f"Bearer {tok}"},
            json={"slot_id": slot["id"], "amount_usd": 80},
            timeout=5,
        )
        print(f"\nPOST {url} -> {r.status_code}")
        print(r.text[:400])


if __name__ == "__main__":
    main()
