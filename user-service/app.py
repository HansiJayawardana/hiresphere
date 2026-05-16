"""
user-service — port 8001
Registration, JWT/Cognito login, profiles, interviewer search.
"""
import hashlib
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "shared"))

from flask import Flask, request, jsonify, g
from flask_cors import CORS
from auth import create_token, require_auth
from http_client import notify

import users_data as store

app = Flask(__name__)
CORS(app)

DOMAINS = ("Backend", "Frontend", "DevOps", "AI/ML", "Mobile")
INTERVIEW_TYPES = ("DSA", "System Design", "Behavioral")
EXPERIENCE_LEVELS = ("Senior", "Staff", "Principal")


def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()


def _profile_with_token(user: dict) -> dict:
    """API JWT carries DB role — Cognito ID tokens do not."""
    profile = store.row_to_dict(user, include_private=True)
    uid = str(profile.get("id") or user.get("pk") or user.get("id") or "")
    if not uid:
        return profile
    role = profile.get("role") or "candidate"
    email = profile.get("email") or ""
    profile["token"] = create_token(uid, email, role)
    return profile


@app.route("/health/live")
def liveness():
    return jsonify({"status": "ok", "service": "user-service", "storage": "dynamodb" if store._use_ddb() else "sqlite"})


@app.route("/health/ready")
def readiness():
    try:
        store.init_db()
        return jsonify({"status": "ready"})
    except Exception as e:
        return jsonify({"status": "not ready", "error": str(e)}), 503


@app.route("/auth/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    for f in ("email", "password", "role", "full_name"):
        if not data.get(f):
            return jsonify({"error": f"Missing: {f}"}), 400
    if data["role"] not in ("candidate", "interviewer"):
        return jsonify({"error": "role must be candidate or interviewer"}), 400
    if store.get_by_email(data["email"]):
        return jsonify({"error": "Email already registered", "hint": "Use a different email."}), 409
    try:
        user = store.create_user(data, hash_pw(data["password"]))
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    notify("UserCreated", email=data["email"], name=data["full_name"])
    uid = user.get("id") or user.get("pk")
    if not uid:
        return jsonify({"error": "Account record is missing id"}), 500
    token = create_token(str(uid), user["email"], user["role"])
    return jsonify({"token": token, "user": store.row_to_dict(user, include_private=True)}), 201


@app.route("/auth/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    user = store.get_by_email(data.get("email", ""))
    if not user or user.get("password_hash") != hash_pw(data.get("password", "")):
        return jsonify({"error": "Invalid credentials"}), 401
    uid = user.get("id") or user.get("pk")
    if not uid:
        return jsonify({"error": "Account record is missing id; re-register or contact admin"}), 500
    role = user.get("role") or "candidate"
    email = user.get("email") or ""
    try:
        token = create_token(str(uid), email, role)
        return jsonify({"token": token, "user": store.row_to_dict(user, include_private=True)})
    except Exception as e:
        return jsonify({"error": "Login failed", "detail": str(e)}), 500


@app.route("/auth/cognito-sync", methods=["POST"])
@require_auth
def cognito_sync():
    data = request.get_json() or {}
    sub = g.user.get("sub") or data.get("sub")
    email = g.user.get("email") or data.get("email")
    role = data.get("role", g.user.get("role", "candidate"))
    if not sub or not email:
        return jsonify({"error": "sub and email required"}), 400
    user = store.get_by_id(sub) or store.get_by_email(email)
    if user:
        uid = user.get("id") or user.get("pk")
        if uid and role in ("candidate", "interviewer") and user.get("role") != role:
            patch = {"role": role}
            if role == "interviewer":
                patch["is_verified"] = True
                if not (user.get("domain") or "").strip():
                    patch["domain"] = (data.get("domain") or "").strip() or "Backend"
                if not float(user.get("hourly_rate") or 0):
                    patch["hourly_rate"] = float(data.get("hourly_rate") or 100)
            user = store.update_user(str(uid), patch) or user
        return jsonify(_profile_with_token(user))
    try:
        user = store.create_user(
            {
                "id": sub,
                "email": email,
                "role": role,
                "full_name": data.get("full_name", email.split("@")[0]),
                "domain": data.get("domain", ""),
                "interview_types": data.get("interview_types", ["DSA"]),
                "specialization_badges": data.get("specialization_badges", ["Verified"]),
                "hourly_rate": float(data.get("hourly_rate", 0)),
            },
            "",
        )
        return jsonify(_profile_with_token(user)), 201
    except Exception as e:
        return jsonify({"error": "Failed to create profile", "detail": str(e)}), 500


@app.route("/users/me", methods=["GET"])
@require_auth
def me():
    user = store.get_by_id(g.user["sub"]) or store.get_by_email(g.user.get("email", ""))
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify(store.row_to_dict(user, include_private=True))


@app.route("/users/me", methods=["PATCH"])
@require_auth
def update_me():
    data = request.get_json() or {}
    allowed = {k: data[k] for k in ("full_name", "bio", "domain", "experience_yrs", "hourly_rate", "experience_level", "interview_types", "specialization_badges") if k in data}
    if not allowed:
        return jsonify({"error": "No updatable fields"}), 400
    user = store.update_user(g.user["sub"], allowed)
    return jsonify(store.row_to_dict(user, include_private=True))


@app.route("/users/<user_id>", methods=["GET"])
@require_auth
def get_user(user_id):
    user = store.get_by_id(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify(store.row_to_dict(user))


@app.route("/users/search/interviewers", methods=["GET"])
@require_auth
def search_interviewers():
    filters = {
        "domain": request.args.get("domain"),
        "interview_type": request.args.get("interview_type"),
        "experience_level": request.args.get("experience_level"),
        "min_experience": request.args.get("min_experience"),
        "max_rate": request.args.get("max_rate"),
        "min_rating": request.args.get("min_rating"),
        "badge": request.args.get("badge"),
        "verified_only": request.args.get("verified_only", "false").lower() == "true",
    }
    page = max(1, int(request.args.get("page", 1)))
    per_page = min(50, int(request.args.get("per_page", 10)))
    rows, total = store.search_interviewers(filters, page, per_page)
    return jsonify(
        {
            "interviewers": [store.row_to_dict(r) for r in rows],
            "total": total,
            "page": page,
            "filters": {"domains": list(DOMAINS), "interview_types": list(INTERVIEW_TYPES), "experience_levels": list(EXPERIENCE_LEVELS)},
        }
    )


@app.route("/internal/users/<user_id>/email", methods=["GET"])
def internal_email(user_id):
    user = store.get_by_id(user_id)
    if not user:
        return jsonify({"error": "Not found"}), 404
    return jsonify({"email": user["email"]})


@app.route("/internal/users/<user_id>/brief", methods=["GET"])
def internal_brief(user_id):
    """Service-to-service: canonical id + role for booking/session auth."""
    user = store.get_by_id(user_id)
    if not user:
        email = (request.args.get("email") or "").strip()
        if email:
            user = store.get_by_email(email)
    if not user:
        return jsonify({"error": "Not found"}), 404
    uid = str(user.get("id") or user.get("pk") or user_id)
    return jsonify(
        {
            "id": uid,
            "role": (user.get("role") or "candidate").lower().strip(),
            "email": user.get("email") or "",
        }
    )


@app.route("/internal/users/<user_id>/rating", methods=["POST"])
def update_rating(user_id):
    data = request.get_json() or {}
    result = store.update_rating(user_id, float(data.get("score", 0)))
    if not result:
        return jsonify({"error": "Not found"}), 404
    return jsonify({"rating": result["rating"], "rating_count": result["rating_count"]})


store.init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 8001)), debug=os.getenv("FLASK_DEBUG") == "1")
