"""
interview-service  — port 8003
Sessions, text chat, collaborative code editor, WebRTC signal relay.
WebSocket via simple_websocket (bundled with Flask) or SSE fallback.
stdlib sqlite3 only.
"""
import os, sys, uuid, datetime, sqlite3, json, threading
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "shared"))
from flask import Flask, request, jsonify, g, Response
from flask_cors import CORS
from auth import require_auth, require_role, decode_token
from config import USER_SERVICE_URL
from db import db_file
from http_client import notify, get_user_email

app = Flask(__name__)
CORS(app)
DB = db_file(os.path.dirname(__file__), "interviews.db")

# In-memory rooms: session_id -> list of SSE queues (one per connected client)
import queue as qmod
_rooms: dict[str, list] = {}
_rooms_lock = threading.Lock()
_code_state: dict[str, str] = {}

def get_db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL"); return c

def init_db():
    with get_db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY, booking_id TEXT,
            candidate_id TEXT NOT NULL, interviewer_id TEXT NOT NULL,
            status TEXT DEFAULT 'scheduled', scheduled_at TEXT,
            started_at TEXT, ended_at TEXT,
            created_at TEXT NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS chat_messages (
            id TEXT PRIMARY KEY, session_id TEXT NOT NULL,
            sender_id TEXT NOT NULL, content TEXT NOT NULL, sent_at TEXT NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS evaluations (
            id TEXT PRIMARY KEY, session_id TEXT NOT NULL,
            interviewer_id TEXT NOT NULL, candidate_id TEXT NOT NULL,
            score INTEGER, feedback TEXT, strengths TEXT, improvements TEXT,
            created_at TEXT NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS recordings (
            id TEXT PRIMARY KEY, session_id TEXT NOT NULL,
            storage_url TEXT NOT NULL, duration_sec INTEGER DEFAULT 0,
            created_at TEXT NOT NULL)""")
        try:
            c.execute("ALTER TABLE evaluations ADD COLUMN strengths TEXT")
            c.execute("ALTER TABLE evaluations ADD COLUMN improvements TEXT")
        except sqlite3.OperationalError:
            pass

def row(r): return dict(r) if r else None

def broadcast(session_id, payload, exclude_q=None):
    msg = json.dumps(payload)
    with _rooms_lock:
        qs = list(_rooms.get(session_id, []))
    for q in qs:
        if q is not exclude_q:
            try: q.put_nowait(msg)
            except Exception: pass

# ── Health ────────────────────────────────────────────────────
@app.route("/health/live")
def liveness(): return jsonify({"status":"ok","service":"interview-service"})
@app.route("/health/ready")
def readiness():
    try: get_db().execute("SELECT 1"); return jsonify({"status":"ready"})
    except Exception as e: return jsonify({"status":"not ready","error":str(e)}), 503

# ── Sessions ──────────────────────────────────────────────────
@app.route("/sessions", methods=["POST"])
@require_auth
def create_session():
    data = request.get_json() or {}
    sid = str(uuid.uuid4())
    now = datetime.datetime.utcnow().isoformat()
    with get_db() as c:
        c.execute("INSERT INTO sessions VALUES (?,?,?,?,?,?,?,?,?)",
                  (sid, data.get("booking_id"), data["candidate_id"], data["interviewer_id"],
                   "scheduled", data.get("scheduled_at"), None, None, now))
        r = c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
    return jsonify(row(r)), 201

@app.route("/sessions", methods=["GET"])
@require_auth
def list_sessions():
    uid, role = g.user["sub"], g.user["role"]
    col = "candidate_id" if role == "candidate" else "interviewer_id"
    with get_db() as c:
        rows = c.execute(f"SELECT * FROM sessions WHERE {col}=? ORDER BY created_at DESC", (uid,)).fetchall()
    return jsonify([row(r) for r in rows])

@app.route("/sessions/<sid>", methods=["GET"])
@require_auth
def get_session(sid):
    with get_db() as c:
        r = c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
    if not r: return jsonify({"error":"Not found"}), 404
    uid = g.user["sub"]
    if uid not in (r["candidate_id"], r["interviewer_id"]):
        return jsonify({"error":"Access denied"}), 403
    return jsonify(row(r))

@app.route("/sessions/<sid>/start", methods=["POST"])
@require_role("interviewer")
def start_session(sid):
    now = datetime.datetime.utcnow().isoformat()
    with get_db() as c:
        r = c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
        if not r or r["interviewer_id"] != g.user["sub"]:
            return jsonify({"error":"Not found or access denied"}), 404
        c.execute("UPDATE sessions SET status='live',started_at=? WHERE id=?", (now, sid))
        r = c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
    broadcast(sid, {"type":"session_started","session_id":sid})
    for uid in (r["candidate_id"], r["interviewer_id"]):
        notify("SessionStarted", email=get_user_email(uid), session_id=sid)
    return jsonify(row(r))

@app.route("/sessions/<sid>/end", methods=["POST"])
@require_role("interviewer")
def end_session(sid):
    now = datetime.datetime.utcnow().isoformat()
    with get_db() as c:
        r = c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
        if not r or r["interviewer_id"] != g.user["sub"]:
            return jsonify({"error":"Not found or access denied"}), 404
        c.execute("UPDATE sessions SET status='completed',ended_at=? WHERE id=?", (now, sid))
        r = c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
    broadcast(sid, {"type":"session_ended","session_id":sid})
    return jsonify(row(r))

# ── Evaluation ────────────────────────────────────────────────
@app.route("/sessions/<sid>/evaluate", methods=["POST"])
@require_role("interviewer")
def evaluate(sid):
    with get_db() as c:
        s = c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
        if not s or s["interviewer_id"] != g.user["sub"]:
            return jsonify({"error":"Not found or access denied"}), 404
        data = request.get_json() or {}
        score = int(data.get("score",0))
        if not 1 <= score <= 5:
            return jsonify({"error":"score must be 1-5"}), 400
        eid = str(uuid.uuid4())
        now = datetime.datetime.utcnow().isoformat()
        c.execute("INSERT INTO evaluations VALUES (?,?,?,?,?,?,?,?,?)",
                  (eid, sid, g.user["sub"], s["candidate_id"], score,
                   data.get("feedback",""), data.get("strengths",""),
                   data.get("improvements",""), now))
        r = c.execute("SELECT * FROM evaluations WHERE id=?", (eid,)).fetchone()
    try:
        import requests as req
        req.post(f"{USER_SERVICE_URL}/internal/users/{s['interviewer_id']}/rating",
                 json={"score":score}, timeout=2)
    except Exception: pass
    return jsonify(row(r)), 201

@app.route("/sessions/<sid>/evaluation", methods=["GET"])
@require_auth
def get_evaluation(sid):
    with get_db() as c:
        r = c.execute("SELECT * FROM evaluations WHERE session_id=?", (sid,)).fetchone()
    if not r: return jsonify({"error":"Not found"}), 404
    return jsonify(row(r))

# ── Chat history ──────────────────────────────────────────────
@app.route("/sessions/<sid>/messages", methods=["GET"])
@require_auth
def get_messages(sid):
    with get_db() as c:
        rows = c.execute("SELECT * FROM chat_messages WHERE session_id=? ORDER BY sent_at", (sid,)).fetchall()
    return jsonify([row(r) for r in rows])

# ── Code editor ───────────────────────────────────────────────
@app.route("/sessions/<sid>/code", methods=["GET"])
@require_auth
def get_code(sid): return jsonify({"session_id":sid,"code":_code_state.get(sid,"")})

@app.route("/sessions/<sid>/code", methods=["PUT"])
@require_auth
def set_code(sid):
    data = request.get_json() or {}
    _code_state[sid] = data.get("code","")
    broadcast(sid, {"type":"code_update","code":_code_state[sid],"sender":g.user["sub"]})
    return jsonify({"saved":True})

# ── SSE real-time stream (replaces WebSocket — no extra deps needed) ──────────
# Connect: GET /sessions/<sid>/stream?token=<JWT>
# Send messages: POST /sessions/<sid>/send  (JSON body, same message types)
#
# Message types client → POST /send:
#   {"type":"chat",   "content":"hello"}
#   {"type":"code",   "code":"..."}
#   {"type":"signal", "signal_type":"offer|answer|ice", "data":{}}
#
# SSE events pushed to all room members:
#   data: {"type":"chat","sender_id":"...","content":"...","sent_at":"..."}
#   data: {"type":"code_update","sender":"...","code":"..."}
#   data: {"type":"signal","sender_id":"...","signal_type":"...","data":{}}
#   data: {"type":"user_joined","user_id":"..."}
#   data: {"type":"user_left","user_id":"..."}
#   data: {"type":"session_started",...}

@app.route("/sessions/<sid>/stream")
def sse_stream(sid):
    token = request.args.get("token","")
    try:
        user = decode_token(token)
    except Exception:
        return jsonify({"error":"Unauthorized"}), 401

    user_id = user["sub"]
    q = qmod.Queue()
    with _rooms_lock:
        _rooms.setdefault(sid, []).append(q)
    broadcast(sid, {"type":"user_joined","user_id":user_id}, exclude_q=q)

    def generate():
        try:
            # Send initial state
            yield f"data: {json.dumps({'type':'init','code':_code_state.get(sid,''),'session_id':sid})}\n\n"
            while True:
                try:
                    msg = q.get(timeout=25)
                    yield f"data: {msg}\n\n"
                except qmod.Empty:
                    yield ": heartbeat\n\n"   # keep-alive
        except GeneratorExit:
            pass
        finally:
            with _rooms_lock:
                lst = _rooms.get(sid, [])
                if q in lst:
                    lst.remove(q)
            broadcast(sid, {"type":"user_left","user_id":user_id})

    return Response(generate(), mimetype="text/event-stream",
                    headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})


@app.route("/sessions/<sid>/send", methods=["POST"])
@require_auth
def send_message(sid):
    data    = request.get_json() or {}
    uid     = g.user["sub"]
    msg_type = data.get("type")

    if msg_type == "chat":
        content = (data.get("content","")).strip()
        if not content:
            return jsonify({"error":"Empty message"}), 400
        mid = str(uuid.uuid4())
        now = datetime.datetime.utcnow().isoformat()
        with get_db() as c:
            c.execute("INSERT INTO chat_messages VALUES (?,?,?,?,?)", (mid,sid,uid,content,now))
        broadcast(sid, {"type":"chat","id":mid,"session_id":sid,
                        "sender_id":uid,"content":content,"sent_at":now})

    elif msg_type == "code":
        _code_state[sid] = data.get("code","")
        broadcast(sid, {"type":"code_update","sender":uid,"code":_code_state[sid]})

    elif msg_type == "signal":
        # WebRTC SDP/ICE relay — forward to other peers
        broadcast(sid, {"type":"signal","sender_id":uid,
                        "signal_type":data.get("signal_type"),
                        "data":data.get("data")})
    else:
        return jsonify({"error":f"Unknown type: {msg_type}"}), 400

    return jsonify({"ok":True})

# ── Recordings (bonus) ────────────────────────────────────────
@app.route("/sessions/<sid>/recordings", methods=["POST"])
@require_role("interviewer")
def add_recording(sid):
    data = request.get_json() or {}
    rid = str(uuid.uuid4())
    now = datetime.datetime.utcnow().isoformat()
    url = data.get("storage_url") or f"s3://hiresphere-recordings/{sid}/{rid}.webm"
    with get_db() as c:
        s = c.execute("SELECT id FROM sessions WHERE id=?", (sid,)).fetchone()
        if not s:
            return jsonify({"error":"Not found"}), 404
        c.execute("INSERT INTO recordings VALUES (?,?,?,?,?)",
                  (rid, sid, url, int(data.get("duration_sec",0)), now))
        r = c.execute("SELECT * FROM recordings WHERE id=?", (rid,)).fetchone()
    return jsonify(row(r)), 201

@app.route("/sessions/<sid>/recordings", methods=["GET"])
@require_auth
def list_recordings(sid):
    with get_db() as c:
        rows = c.execute("SELECT * FROM recordings WHERE session_id=? ORDER BY created_at", (sid,)).fetchall()
    return jsonify([row(r) for r in rows])

# ── Internal ──────────────────────────────────────────────────
@app.route("/internal/sessions/from-booking", methods=["POST"])
def create_from_booking():
    data = request.get_json() or {}
    sid = str(uuid.uuid4())
    now = datetime.datetime.utcnow().isoformat()
    with get_db() as c:
        c.execute("INSERT INTO sessions VALUES (?,?,?,?,?,?,?,?,?)",
                  (sid, data.get("booking_id"), data["candidate_id"],
                   data["interviewer_id"], "scheduled", data.get("start_time"), None, None, now))
        r = c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
    return jsonify(row(r)), 201

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 8003)), debug=os.getenv("FLASK_DEBUG")=="1", threaded=True)
