"""
notification-service  — port 8004
Event-driven notifications. Replaces AWS SES + SNS with console stub.
In-process queue replaces SQS.
stdlib sqlite3 only.
"""
import os, sys, uuid, datetime, sqlite3, smtplib, queue, threading
from email.mime.text import MIMEText
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "shared"))
from flask import Flask, request, jsonify
from flask_cors import CORS
from db import db_file

app = Flask(__name__)
CORS(app)
DB = db_file(os.path.dirname(__file__), "notifications.db")

SMTP_HOST  = os.getenv("SMTP_HOST","")
SMTP_PORT  = int(os.getenv("SMTP_PORT","587"))
SMTP_USER  = os.getenv("SMTP_USER","")
SMTP_PASS  = os.getenv("SMTP_PASS","")
FROM_EMAIL = os.getenv("FROM_EMAIL","noreply@hiresphere.local")

_event_queue: queue.Queue = queue.Queue()

def get_db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL"); return c

def init_db():
    with get_db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS notification_log (
            id TEXT PRIMARY KEY, event TEXT NOT NULL, recipient TEXT,
            subject TEXT, body TEXT, status TEXT DEFAULT 'sent',
            created_at TEXT NOT NULL)""")

TEMPLATES = {
    "UserCreated":      ("Welcome to HireSphere!",
                         lambda d: f"Hi {d.get('name','there')},\n\nWelcome to HireSphere! Your account is ready.\n\n— The HireSphere Team"),
    "BookingRequested": ("New booking request — HireSphere",
                         lambda d: f"Booking {d.get('booking_id','')} is awaiting your approval.\nSession: {d.get('start_time','TBD')}"),
    "BookingConfirmed": ("Your booking is confirmed — HireSphere",
                         lambda d: f"Booking {d.get('booking_id','')} confirmed.\nSession: {d.get('start_time','TBD')}\n\nGood luck!"),
    "BookingCancelled": ("Booking cancelled — HireSphere",
                         lambda d: f"Your booking {d.get('booking_id','')} was cancelled. A refund has been initiated if applicable."),
    "BookingCompleted": ("Session complete — view your evaluation",
                         lambda d: "Your interview session is complete. Log in to see your evaluation."),
    "SessionStarted":   ("Your session is live!",
                         lambda d: f"Session {d.get('session_id','')} has started. Join now!"),
    "NewMessage":       ("New message on HireSphere",
                         lambda d: f"You have a new message.\nPreview: {d.get('preview','')}"),
}

def send_email(to, subject, body):
    if not SMTP_HOST:
        print(f"\n{'='*60}\n[SES STUB] To: {to}\n[SES STUB] Subject: {subject}\n[SES STUB] Body:\n{body}\n{'='*60}\n", flush=True)
        return "stub"
    try:
        msg = MIMEText(body); msg["Subject"]=subject; msg["From"]=FROM_EMAIL; msg["To"]=to
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as s:
            s.starttls()
            if SMTP_USER: s.login(SMTP_USER, SMTP_PASS)
            s.sendmail(FROM_EMAIL, [to], msg.as_string())
        return "sent"
    except Exception as e:
        print(f"[EMAIL ERROR] {e}"); return "failed"

def process_event(event):
    name      = event.get("event","Unknown")
    recipient = event.get("email","")
    tmpl      = TEMPLATES.get(name)
    if not tmpl:
        print(f"[notification-service] Unknown event: {name}"); return
    subject, body_fn = tmpl
    body   = body_fn(event)
    status = send_email(recipient, subject, body) if recipient else "no_recipient"
    now    = datetime.datetime.utcnow().isoformat()
    with get_db() as c:
        c.execute("INSERT INTO notification_log VALUES (?,?,?,?,?,?,?)",
                  (str(uuid.uuid4()), name, recipient, subject, body, status, now))

def _worker():
    while True:
        ev = _event_queue.get()
        try: process_event(ev)
        except Exception as e: print(f"[worker error] {e}")
        finally: _event_queue.task_done()

threading.Thread(target=_worker, daemon=True, name="NotifWorker").start()

@app.route("/health/live")
def liveness(): return jsonify({"status":"ok","service":"notification-service"})
@app.route("/health/ready")
def readiness(): return jsonify({"status":"ready","queue_size":_event_queue.qsize()})

@app.route("/internal/notify", methods=["POST"])
def internal_notify():
    data = request.get_json() or {}
    if "event" not in data:
        return jsonify({"error":"Missing 'event'"}), 400
    _event_queue.put(data)
    return jsonify({"queued":True,"event":data["event"]}), 202

@app.route("/notifications", methods=["GET"])
def list_notifications():
    with get_db() as c:
        rows = c.execute("SELECT * FROM notification_log ORDER BY created_at DESC LIMIT 50").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/notifications/test", methods=["POST"])
def send_test():
    data = request.get_json() or {}
    _event_queue.put({"event":data.get("event","UserCreated"),
                       "email":data.get("email","test@example.com"),
                       "name":data.get("name","Test User")})
    return jsonify({"queued":True})

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 8004)), debug=os.getenv("FLASK_DEBUG")=="1")
