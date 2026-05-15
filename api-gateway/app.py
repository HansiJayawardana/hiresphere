"""
api-gateway — port 8080
Single entry point routing to microservices with circuit breakers and graceful degradation.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "shared"))

import requests
from flask import Flask, request, Response, jsonify
from flask_cors import CORS
from circuit_breaker import CircuitBreaker
from config import (
    USER_SERVICE_URL,
    BOOKING_SERVICE_URL,
    INTERVIEW_SERVICE_URL,
    NOTIFICATION_SERVICE_URL,
    SUBMISSION_SERVICE_URL,
    MESSAGING_SERVICE_URL,
)

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

ROUTES = {
    "users": USER_SERVICE_URL,
    "auth": USER_SERVICE_URL,
    "bookings": BOOKING_SERVICE_URL,
    "availability": BOOKING_SERVICE_URL,
    "packages": BOOKING_SERVICE_URL,
    "sessions": INTERVIEW_SERVICE_URL,
    "submissions": SUBMISSION_SERVICE_URL,
    "messages": MESSAGING_SERVICE_URL,
    "notifications": NOTIFICATION_SERVICE_URL,
}

breakers = {name: CircuitBreaker(name) for name in ROUTES}


def _target_url(path: str) -> tuple[str, CircuitBreaker] | tuple[None, None]:
    parts = path.strip("/").split("/")
    if not parts or not parts[0]:
        return None, None
    prefix = parts[0]
    base = ROUTES.get(prefix)
    if not base:
        return None, None
    return f"{base}/{path}", breakers[prefix]


@app.route("/health/live")
def liveness():
    return jsonify({"status": "ok", "service": "api-gateway"})


@app.route("/health/ready")
def readiness():
    statuses = {}
    for name, url in ROUTES.items():
        try:
            r = requests.get(f"{url}/health/live", timeout=2)
            statuses[name] = r.status_code == 200
        except Exception:
            statuses[name] = False
    ok = any(statuses.values())
    return jsonify({"status": "ready" if ok else "degraded", "services": statuses}), 200 if ok else 503


@app.route("/api/<path:subpath>", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
def proxy(subpath):
    full_path = subpath
    url, breaker = _target_url(full_path)
    if not url:
        return jsonify({"error": "Unknown route", "path": full_path}), 404

    headers = {k: v for k, v in request.headers if k.lower() != "host"}
    files = None
    data = request.get_data()
    content_type = request.content_type

    if request.files:
        files = [(k, (f.filename, f.stream, f.content_type)) for k, f in request.files.items()]
        data = {k: v for k, v in request.form.items()}
        content_type = None

    stream_path = "/stream" in url and request.method == "GET"

    def call_upstream():
        return requests.request(
            method=request.method,
            url=url,
            headers=headers if not files else {k: v for k, v in headers.items() if k.lower() != "content-type"},
            data=data if not files else data,
            files=files,
            params=request.args,
            timeout=120,
            stream=stream_path,
        )

    def degraded():
        return jsonify(
            {
                "error": "Service temporarily unavailable",
                "service": full_path.split("/")[0],
                "degraded": True,
            }
        ), 503

    try:
        resp = breaker.call(call_upstream, fallback=degraded)
        if stream_path:
            excluded = ("content-encoding", "content-length", "transfer-encoding", "connection")
            out_headers = [(k, v) for k, v in resp.headers.items() if k.lower() not in excluded]

            def generate():
                for chunk in resp.iter_content(chunk_size=None):
                    if chunk:
                        yield chunk

            return Response(generate(), status=resp.status_code, headers=out_headers)
        excluded = ("content-encoding", "content-length", "transfer-encoding", "connection")
        out_headers = [(k, v) for k, v in resp.headers.items() if k.lower() not in excluded]
        return Response(resp.content, status=resp.status_code, headers=out_headers)
    except Exception as e:
        return jsonify({"error": str(e), "degraded": True}), 503


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 8080)), debug=os.getenv("FLASK_DEBUG") == "1")
