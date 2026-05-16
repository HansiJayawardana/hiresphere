"""
submission-service — port 8005
Coding challenge submissions (file upload or GitHub link) and interviewer annotations.
"""
import os
import sys
import uuid
import datetime
import sqlite3
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "shared"))

from flask import Flask, request, jsonify, g
from flask_cors import CORS
from werkzeug.utils import secure_filename
from auth import require_auth, require_role
from config import UPLOAD_DIR, S3_BUCKET
from db import db_file

app = Flask(__name__)
CORS(app)
DB = db_file(os.path.dirname(__file__), "submissions.db")
os.makedirs(UPLOAD_DIR, exist_ok=True)
MAX_FILE_MB = 10


def get_db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


def init_db():
    with get_db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS submissions (
            id TEXT PRIMARY KEY, candidate_id TEXT NOT NULL,
            challenge_title TEXT NOT NULL, github_url TEXT,
            file_name TEXT, file_path TEXT,
            status TEXT DEFAULT 'submitted', created_at TEXT NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS annotations (
            id TEXT PRIMARY KEY, submission_id TEXT NOT NULL,
            interviewer_id TEXT NOT NULL, comment TEXT NOT NULL,
            line_ref TEXT, created_at TEXT NOT NULL)""")


def row(r):
    return dict(r) if r else None


@app.route("/health/live")
def liveness():
    return jsonify({"status": "ok", "service": "submission-service"})


@app.route("/health/ready")
def readiness():
    try:
        get_db().execute("SELECT 1")
        return jsonify({"status": "ready"})
    except Exception as e:
        return jsonify({"status": "not ready", "error": str(e)}), 503


@app.route("/submissions", methods=["POST"])
@require_role("candidate")
def create_submission():
    json_body = request.get_json(silent=True) or {}
    title = request.form.get("challenge_title") or json_body.get("challenge_title")
    github_url = request.form.get("github_url") or json_body.get("github_url")
    if not title:
        return jsonify({"error": "challenge_title required"}), 400
    sid = str(uuid.uuid4())
    now = datetime.datetime.utcnow().isoformat()
    file_name, file_path = None, None
    if "file" in request.files:
        f = request.files["file"]
        if f.filename:
            f.seek(0, os.SEEK_END)
            size_mb = f.tell() / (1024 * 1024)
            f.seek(0)
            if size_mb > MAX_FILE_MB:
                return jsonify({"error": f"File too large (max {MAX_FILE_MB} MB)"}), 413
            file_name = secure_filename(f.filename)
            file_path = os.path.join(UPLOAD_DIR, f"{sid}_{file_name}")
            f.save(file_path)
            if S3_BUCKET:
                try:
                    import boto3

                    boto3.client("s3").upload_file(
                        file_path, S3_BUCKET, f"submissions/{sid}/{file_name}"
                    )
                except Exception:
                    pass
    if not github_url and not file_path:
        return jsonify({"error": "Provide a file upload or github_url"}), 400
    with get_db() as c:
        c.execute(
            "INSERT INTO submissions VALUES (?,?,?,?,?,?,?,?)",
            (sid, g.user["sub"], title, github_url or "", file_name, file_path, "submitted", now),
        )
        r = c.execute("SELECT * FROM submissions WHERE id=?", (sid,)).fetchone()
    d = row(r)
    d.pop("file_path", None)
    return jsonify(d), 201


@app.route("/submissions", methods=["GET"])
@require_auth
def list_submissions():
    with get_db() as c:
        if g.user["role"] == "candidate":
            rows = c.execute(
                "SELECT * FROM submissions WHERE candidate_id=? ORDER BY created_at DESC",
                (g.user["sub"],),
            ).fetchall()
        else:
            rows = c.execute("SELECT * FROM submissions ORDER BY created_at DESC").fetchall()
    out = []
    with get_db() as c:
        for r in rows:
            d = row(r)
            d.pop("file_path", None)
            anns = c.execute(
                "SELECT * FROM annotations WHERE submission_id=? ORDER BY created_at",
                (d["id"],),
            ).fetchall()
            d["annotations"] = [row(a) for a in anns]
            out.append(d)
    return jsonify(out)


@app.route("/submissions/<submission_id>", methods=["GET"])
@require_auth
def get_submission(submission_id):
    with get_db() as c:
        r = c.execute("SELECT * FROM submissions WHERE id=?", (submission_id,)).fetchone()
        anns = c.execute(
            "SELECT * FROM annotations WHERE submission_id=? ORDER BY created_at",
            (submission_id,),
        ).fetchall()
    if not r:
        return jsonify({"error": "Not found"}), 404
    d = row(r)
    if g.user["role"] == "candidate" and d["candidate_id"] != g.user["sub"]:
        return jsonify({"error": "Access denied"}), 403
    d.pop("file_path", None)
    d["annotations"] = [row(a) for a in anns]
    return jsonify(d)


@app.route("/submissions/<submission_id>/annotate", methods=["POST"])
@require_role("interviewer")
def annotate(submission_id):
    data = request.get_json() or {}
    if not data.get("comment"):
        return jsonify({"error": "comment required"}), 400
    aid = str(uuid.uuid4())
    now = datetime.datetime.utcnow().isoformat()
    with get_db() as c:
        sub = c.execute("SELECT id FROM submissions WHERE id=?", (submission_id,)).fetchone()
        if not sub:
            return jsonify({"error": "Not found"}), 404
        c.execute(
            "INSERT INTO annotations VALUES (?,?,?,?,?,?)",
            (aid, submission_id, g.user["sub"], data["comment"], data.get("line_ref"), now),
        )
        c.execute("UPDATE submissions SET status='reviewed' WHERE id=?", (submission_id,))
        r = c.execute("SELECT * FROM annotations WHERE id=?", (aid,)).fetchone()
    return jsonify(row(r)), 201


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 8005)), debug=os.getenv("FLASK_DEBUG") == "1")
