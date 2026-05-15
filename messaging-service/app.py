"""
messaging-service — port 8006
Direct messaging between candidates and interviewers (SQS stub via in-process queue).
"""
import os
import sys
import uuid
import datetime
import sqlite3
import queue
import threading

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "shared"))

from flask import Flask, request, jsonify, g
from flask_cors import CORS
from auth import require_auth
from db import db_file
from http_client import notify, get_user_email

app = Flask(__name__)
CORS(app)
DB = db_file(os.path.dirname(__file__), "messages.db")
_msg_queue: queue.Queue = queue.Queue()


def get_db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


def init_db():
    with get_db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS messages (
            id TEXT PRIMARY KEY, sender_id TEXT NOT NULL, recipient_id TEXT NOT NULL,
            content TEXT NOT NULL, is_read INTEGER DEFAULT 0, created_at TEXT NOT NULL)""")


def row(r):
    return dict(r) if r else None


def _delivery_worker():
    while True:
        msg = _msg_queue.get()
        try:
            email = get_user_email(msg["recipient_id"])
            if email:
                notify(
                    "NewMessage",
                    email=email,
                    sender_id=msg["sender_id"],
                    preview=msg["content"][:120],
                )
        except Exception:
            pass
        finally:
            _msg_queue.task_done()


threading.Thread(target=_delivery_worker, daemon=True).start()


@app.route("/health/live")
def liveness():
    return jsonify({"status": "ok", "service": "messaging-service"})


@app.route("/health/ready")
def readiness():
    try:
        get_db().execute("SELECT 1")
        return jsonify({"status": "ready", "queue_size": _msg_queue.qsize()})
    except Exception as e:
        return jsonify({"status": "not ready", "error": str(e)}), 503


@app.route("/messages", methods=["POST"])
@require_auth
def send_message():
    data = request.get_json() or {}
    recipient = data.get("recipient_id")
    content = (data.get("content") or "").strip()
    if not recipient or not content:
        return jsonify({"error": "recipient_id and content required"}), 400
    mid = str(uuid.uuid4())
    now = datetime.datetime.utcnow().isoformat()
    with get_db() as c:
        c.execute(
            "INSERT INTO messages VALUES (?,?,?,?,0,?)",
            (mid, g.user["sub"], recipient, content, now),
        )
        r = c.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
    _msg_queue.put({"sender_id": g.user["sub"], "recipient_id": recipient, "content": content})
    return jsonify(row(r)), 201


@app.route("/messages/conversations", methods=["GET"])
@require_auth
def conversations():
    uid = g.user["sub"]
    with get_db() as c:
        rows = c.execute(
            """
            SELECT DISTINCT
                CASE WHEN sender_id=? THEN recipient_id ELSE sender_id END AS peer_id,
                MAX(created_at) AS last_at
            FROM messages WHERE sender_id=? OR recipient_id=?
            GROUP BY peer_id ORDER BY last_at DESC
            """,
            (uid, uid, uid),
        ).fetchall()
    return jsonify([{"peer_id": r["peer_id"], "last_at": r["last_at"]} for r in rows])


@app.route("/messages/<peer_id>", methods=["GET"])
@require_auth
def thread(peer_id):
    uid = g.user["sub"]
    with get_db() as c:
        rows = c.execute(
            """SELECT * FROM messages
               WHERE (sender_id=? AND recipient_id=?) OR (sender_id=? AND recipient_id=?)
               ORDER BY created_at""",
            (uid, peer_id, peer_id, uid),
        ).fetchall()
        c.execute(
            "UPDATE messages SET is_read=1 WHERE recipient_id=? AND sender_id=?",
            (uid, peer_id),
        )
    return jsonify([row(r) for r in rows])


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 8006)), debug=os.getenv("FLASK_DEBUG") == "1")
