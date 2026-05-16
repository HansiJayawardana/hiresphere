"""
booking-service — port 8002
Availability, booking lifecycle (pending/accept/reject), packages, payment stub + circuit breaker.
"""
import os
import sys
import uuid
import datetime
import sqlite3
import time
import random
import threading
from contextlib import contextmanager

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "shared"))

from flask import Flask, request, jsonify, g
from flask_cors import CORS
from auth import require_auth, require_role
from circuit_breaker import CircuitBreaker, retry_with_backoff
from config import INTERVIEW_SERVICE_URL
from db import db_file
from http_client import notify, get_user_email
import requests

app = Flask(__name__)
CORS(app)
DB = db_file(os.path.dirname(__file__), "bookings.db")

payment_breaker = CircuitBreaker("stripe", failure_threshold=3, recovery_timeout=20.0)


@contextmanager
def get_db():
    conn = sqlite3.connect(DB, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with get_db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS availability_slots (
            id TEXT PRIMARY KEY, interviewer_id TEXT NOT NULL,
            start_time TEXT NOT NULL, end_time TEXT NOT NULL,
            is_booked INTEGER DEFAULT 0)""")
        c.execute("""CREATE TABLE IF NOT EXISTS bookings (
            id TEXT PRIMARY KEY, candidate_id TEXT NOT NULL,
            interviewer_id TEXT NOT NULL, slot_id TEXT NOT NULL,
            package_id TEXT,
            status TEXT DEFAULT 'pending', payment_status TEXT DEFAULT 'unpaid',
            payment_ref TEXT, amount_usd REAL DEFAULT 0.0,
            notes TEXT DEFAULT '', created_at TEXT NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS packages (
            id TEXT PRIMARY KEY, interviewer_id TEXT NOT NULL,
            name TEXT NOT NULL, sessions_count INTEGER NOT NULL,
            price_usd REAL NOT NULL, description TEXT DEFAULT '',
            is_active INTEGER DEFAULT 1, created_at TEXT NOT NULL)""")
        try:
            c.execute("ALTER TABLE bookings ADD COLUMN package_id TEXT")
        except sqlite3.OperationalError:
            pass


def row(r):
    return dict(r) if r else None


def stripe_charge(amount_usd):
    if random.random() < 0.05:
        raise ConnectionError("Stripe API unreachable (simulated outage)")
    return {"id": f"pi_sim_{uuid.uuid4().hex[:16]}", "status": "succeeded"}


def charge_payment(amount_usd):
    def attempt():
        return stripe_charge(amount_usd)

    return payment_breaker.call(
        lambda: retry_with_backoff(attempt, attempts=3),
        fallback=None,
    )


def _fire_booking_event_sync(event, booking, extra=None):
    if not booking:
        return
    payload = {
        "booking_id": booking["id"],
        "candidate_id": booking["candidate_id"],
        "interviewer_id": booking["interviewer_id"],
        "email": get_user_email(booking["candidate_id"]),
        **(extra or {}),
    }
    notify(event, **payload)
    interviewer_email = get_user_email(booking["interviewer_id"])
    if interviewer_email and event == "BookingRequested":
        notify(event, email=interviewer_email, **{k: v for k, v in payload.items() if k != "email"})


def fire_booking_event(event, booking, extra=None):
    try:
        threading.Thread(
            target=_fire_booking_event_sync,
            args=(event, booking, extra),
            daemon=True,
        ).start()
    except Exception:
        pass


@app.route("/health/live")
def liveness():
    return jsonify({"status": "ok", "service": "booking-service"})


@app.route("/health/ready")
def readiness():
    try:
        init_db()
        with get_db() as c:
            c.execute("SELECT 1")
        return jsonify({"status": "ready", "circuit": payment_breaker.state.value})
    except Exception as e:
        return jsonify({"status": "not ready", "error": str(e)}), 503


# ── Packages ──────────────────────────────────────────────────
@app.route("/packages", methods=["POST"])
@require_role("interviewer")
def create_package():
    data = request.get_json() or {}
    pid = str(uuid.uuid4())
    now = datetime.datetime.utcnow().isoformat()
    with get_db() as c:
        c.execute(
            "INSERT INTO packages VALUES (?,?,?,?,?,?,?,?)",
            (
                pid,
                g.user["sub"],
                data.get("name", "Bundle"),
                int(data.get("sessions_count", 3)),
                float(data.get("price_usd", 0)),
                data.get("description", ""),
                1,
                now,
            ),
        )
        r = c.execute("SELECT * FROM packages WHERE id=?", (pid,)).fetchone()
    return jsonify(row(r)), 201


@app.route("/packages/<interviewer_id>", methods=["GET"])
@require_auth
def list_packages(interviewer_id):
    with get_db() as c:
        rows = c.execute(
            "SELECT * FROM packages WHERE interviewer_id=? AND is_active=1",
            (interviewer_id,),
        ).fetchall()
    return jsonify([row(r) for r in rows])


@app.route("/packages/<package_id>/book", methods=["POST"])
@require_role("candidate")
def book_package(package_id):
    with get_db() as c:
        pkg = c.execute("SELECT * FROM packages WHERE id=? AND is_active=1", (package_id,)).fetchone()
    if not pkg:
        return jsonify({"error": "Package not found"}), 404
    bid = str(uuid.uuid4())
    now = datetime.datetime.utcnow().isoformat()
    with get_db() as c:
        c.execute(
            "INSERT INTO bookings VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                bid,
                g.user["sub"],
                pkg["interviewer_id"],
                "",
                package_id,
                "pending",
                "unpaid",
                None,
                pkg["price_usd"],
                f"Package: {pkg['name']} ({pkg['sessions_count']} sessions)",
                now,
            ),
        )
        b = c.execute("SELECT * FROM bookings WHERE id=?", (bid,)).fetchone()
    fire_booking_event("BookingRequested", row(b))
    return jsonify(row(b)), 201


# ── Availability ──────────────────────────────────────────────
@app.route("/availability", methods=["POST"])
@require_role("interviewer")
def add_slot():
    data = request.get_json() or {}
    try:
        start = datetime.datetime.fromisoformat(
            data["start_time"].replace("Z", "+00:00")
        )
        end = datetime.datetime.fromisoformat(data["end_time"].replace("Z", "+00:00"))
    except (KeyError, ValueError) as e:
        return jsonify({"error": f"Invalid datetime: {e}"}), 400
    if end <= start:
        return jsonify({
            "error": "End time must be after start time (e.g. start 11:00 AM, end 12:00 PM — not 12:00 AM midnight).",
        }), 400
    sid = str(uuid.uuid4())
    with get_db() as c:
        c.execute(
            "INSERT INTO availability_slots VALUES (?,?,?,?,0)",
            (sid, g.user["sub"], start.isoformat(), end.isoformat()),
        )
        r = c.execute("SELECT * FROM availability_slots WHERE id=?", (sid,)).fetchone()
    return jsonify(row(r)), 201


@app.route("/availability/<interviewer_id>", methods=["GET"])
@require_auth
def get_slots(interviewer_id):
    uid = g.user.get("sub", "")
    with get_db() as c:
        rows = c.execute(
            "SELECT * FROM availability_slots WHERE interviewer_id=? AND is_booked=0 ORDER BY start_time",
            (interviewer_id,),
        ).fetchall()
        out = []
        for r in rows:
            item = row(r)
            pend = c.execute(
                "SELECT id, candidate_id, status FROM bookings WHERE slot_id=? AND status='pending'",
                (r["id"],),
            ).fetchone()
            if pend:
                item["pending_booking_id"] = pend["id"]
                item["pending_by_you"] = pend["candidate_id"] == uid
            else:
                item["pending_booking_id"] = None
                item["pending_by_you"] = False
            out.append(item)
    return jsonify(out)


@app.route("/availability/<slot_id>", methods=["DELETE"])
@require_role("interviewer")
def delete_slot(slot_id):
    with get_db() as c:
        r = c.execute("SELECT * FROM availability_slots WHERE id=?", (slot_id,)).fetchone()
        if not r or r["interviewer_id"] != g.user["sub"]:
            return jsonify({"error": "Not found or access denied"}), 404
        if r["is_booked"]:
            return jsonify({"error": "Cannot delete a booked slot"}), 409
        c.execute("DELETE FROM availability_slots WHERE id=?", (slot_id,))
    return jsonify({"deleted": slot_id})


# ── Bookings ──────────────────────────────────────────────────
@app.route("/bookings", methods=["POST"])
@require_role("candidate")
def create_booking():
    try:
        data = request.get_json() or {}
        slot_id = data.get("slot_id", "")
        if not slot_id:
            return jsonify({"error": "slot_id is required"}), 400
        with get_db() as c:
            slot = c.execute(
                "SELECT * FROM availability_slots WHERE id=?", (slot_id,)
            ).fetchone()
        if not slot:
            return jsonify({"error": "Slot not found"}), 404
        if slot["is_booked"]:
            return jsonify({"error": "Slot already booked"}), 409
        amount = float(data.get("amount_usd", 0.0))
        bid = str(uuid.uuid4())
        now = datetime.datetime.utcnow().isoformat()
        with get_db() as c:
            pending = c.execute(
                "SELECT * FROM bookings WHERE slot_id=? AND status='pending'",
                (slot_id,),
            ).fetchone()
            if pending:
                if pending["candidate_id"] == g.user["sub"]:
                    return jsonify(row(pending)), 200
                return jsonify(
                    {
                        "error": "Another candidate already requested this slot. Pick a different time.",
                    }
                ), 409
            c.execute(
                """INSERT INTO bookings
                (id,candidate_id,interviewer_id,slot_id,package_id,status,payment_status,payment_ref,amount_usd,notes,created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    bid,
                    g.user["sub"],
                    slot["interviewer_id"],
                    slot["id"],
                    None,
                    "pending",
                    "unpaid",
                    None,
                    amount,
                    data.get("notes", ""),
                    now,
                ),
            )
            b = c.execute("SELECT * FROM bookings WHERE id=?", (bid,)).fetchone()
        fire_booking_event("BookingRequested", row(b), {"start_time": slot["start_time"]})
        return jsonify(row(b)), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/bookings/<booking_id>/accept", methods=["POST"])
@require_role("interviewer")
def accept_booking(booking_id):
    with get_db() as c:
        b = c.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
    if not b or b["interviewer_id"] != g.user["sub"]:
        return jsonify({"error": "Not found or access denied"}), 404
    if b["status"] != "pending":
        return jsonify({"error": f"Cannot accept booking in status {b['status']}"}), 409
    try:
        payment = charge_payment(float(b["amount_usd"]))
        if payment is None:
            return jsonify({"error": "Payment service unavailable (circuit open)"}), 503
        pay_status, pay_ref = "paid", payment["id"]
    except Exception as e:
        return jsonify({"error": str(e)}), 503
    with get_db() as c:
        if b["slot_id"]:
            c.execute("UPDATE availability_slots SET is_booked=1 WHERE id=?", (b["slot_id"],))
        c.execute(
            "UPDATE bookings SET status='confirmed',payment_status=?,payment_ref=? WHERE id=?",
            (pay_status, pay_ref, booking_id),
        )
        b = c.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
        slot = None
        if b["slot_id"]:
            slot = c.execute("SELECT * FROM availability_slots WHERE id=?", (b["slot_id"],)).fetchone()
    fire_booking_event(
        "BookingConfirmed",
        row(b),
        {"start_time": slot["start_time"] if slot else "TBD"},
    )
    try:
        requests.post(
            f"{INTERVIEW_SERVICE_URL}/internal/sessions/from-booking",
            json={
                "booking_id": booking_id,
                "candidate_id": b["candidate_id"],
                "interviewer_id": b["interviewer_id"],
                "start_time": slot["start_time"] if slot else None,
            },
            timeout=3,
        )
    except Exception:
        pass
    return jsonify(row(b))


@app.route("/bookings/<booking_id>/reject", methods=["POST"])
@require_role("interviewer")
def reject_booking(booking_id):
    with get_db() as c:
        b = c.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
        if not b or b["interviewer_id"] != g.user["sub"]:
            return jsonify({"error": "Not found or access denied"}), 404
        if b["status"] != "pending":
            return jsonify({"error": f"Cannot reject booking in status {b['status']}"}), 409
        c.execute("UPDATE bookings SET status='rejected' WHERE id=?", (booking_id,))
        b = c.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
    fire_booking_event("BookingCancelled", row(b))
    return jsonify(row(b))


def _booking_with_slot(c, booking_row):
    d = row(booking_row)
    if d.get("slot_id"):
        slot = c.execute(
            "SELECT start_time, end_time FROM availability_slots WHERE id=?",
            (d["slot_id"],),
        ).fetchone()
        if slot:
            d["slot_start_time"] = slot["start_time"]
            d["slot_end_time"] = slot["end_time"]
    return d


@app.route("/bookings", methods=["GET"])
@require_auth
def list_bookings():
    uid = str(g.user.get("sub") or g.user.get("id") or "")
    role = (g.user.get("role") or "candidate").lower().strip()
    with get_db() as c:
        if role == "interviewer":
            rows = c.execute(
                "SELECT * FROM bookings WHERE interviewer_id=? ORDER BY created_at DESC",
                (uid,),
            ).fetchall()
        else:
            rows = c.execute(
                "SELECT * FROM bookings WHERE candidate_id=? ORDER BY created_at DESC",
                (uid,),
            ).fetchall()
        return jsonify([_booking_with_slot(c, r) for r in rows])


@app.route("/bookings/<booking_id>", methods=["GET"])
@require_auth
def get_booking(booking_id):
    with get_db() as c:
        b = c.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
    if not b:
        return jsonify({"error": "Not found"}), 404
    uid = g.user["sub"]
    if b["candidate_id"] != uid and b["interviewer_id"] != uid:
        return jsonify({"error": "Access denied"}), 403
    return jsonify(row(b))


@app.route("/bookings/<booking_id>/cancel", methods=["POST"])
@require_auth
def cancel_booking(booking_id):
    with get_db() as c:
        b = c.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
        if not b:
            return jsonify({"error": "Not found"}), 404
        uid = g.user["sub"]
        if b["candidate_id"] != uid and b["interviewer_id"] != uid:
            return jsonify({"error": "Access denied"}), 403
        if b["status"] in ("cancelled", "completed", "rejected"):
            return jsonify({"error": f"Cannot cancel a {b['status']} booking"}), 409
        pay_status = "refunded" if b["payment_status"] == "paid" else b["payment_status"]
        c.execute(
            "UPDATE bookings SET status='cancelled',payment_status=? WHERE id=?",
            (pay_status, booking_id),
        )
        if b["slot_id"]:
            c.execute("UPDATE availability_slots SET is_booked=0 WHERE id=?", (b["slot_id"],))
        b = c.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
    fire_booking_event("BookingCancelled", row(b))
    return jsonify(row(b))


@app.route("/bookings/<booking_id>/complete", methods=["POST"])
@require_role("interviewer")
def complete_booking(booking_id):
    with get_db() as c:
        b = c.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
        if not b or b["interviewer_id"] != g.user["sub"]:
            return jsonify({"error": "Not found or access denied"}), 404
        c.execute("UPDATE bookings SET status='completed' WHERE id=?", (booking_id,))
        b = c.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
    fire_booking_event("BookingCompleted", row(b))
    return jsonify(row(b))


@app.route("/internal/interviewers-with-slots", methods=["GET"])
def internal_interviewers_with_slots():
    """Cluster-internal: interviewer IDs that have at least one open slot."""
    with get_db() as c:
        rows = c.execute(
            "SELECT DISTINCT interviewer_id FROM availability_slots WHERE is_booked=0"
        ).fetchall()
    return jsonify({"interviewer_ids": [r["interviewer_id"] for r in rows]})


# Gunicorn does not run `if __name__ == "__main__"` — create tables at import.
init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 8002)), debug=os.getenv("FLASK_DEBUG") == "1")
