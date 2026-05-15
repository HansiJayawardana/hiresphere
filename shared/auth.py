"""JWT auth — local HS256 or AWS Cognito RS256 (User Pool)."""
import datetime
from functools import wraps

import jwt
import requests
from flask import g, jsonify, request

from config import COGNITO_CLIENT_ID, COGNITO_REGION, COGNITO_USER_POOL_ID, JWT_SECRET

SECRET = JWT_SECRET
ALGORITHM = "HS256"
TOKEN_TTL_HOURS = 24

_jwks_cache: dict | None = None


def _cognito_issuer() -> str:
    return f"https://cognito-idp.{COGNITO_REGION}.amazonaws.com/{COGNITO_USER_POOL_ID}"


def _get_cognito_jwks() -> dict:
    global _jwks_cache
    if _jwks_cache is None:
        url = f"{_cognito_issuer()}/.well-known/jwks.json"
        _jwks_cache = requests.get(url, timeout=5).json()
    return _jwks_cache


def _decode_cognito(token: str) -> dict:
    jwks = _get_cognito_jwks()
    header = jwt.get_unverified_header(token)
    kid = header.get("kid")
    key = next((k for k in jwks["keys"] if k["kid"] == kid), None)
    if not key:
        raise jwt.InvalidTokenError("Unknown key id")
    public_key = jwt.algorithms.RSAAlgorithm.from_jwk(key)
    payload = jwt.decode(
        token,
        public_key,
        algorithms=["RS256"],
        audience=COGNITO_CLIENT_ID or None,
        issuer=_cognito_issuer(),
        options={"verify_aud": bool(COGNITO_CLIENT_ID)},
    )
    role = payload.get("custom:role") or payload.get("role", "candidate")
    return {
        "sub": payload.get("sub"),
        "email": payload.get("email"),
        "role": role,
        "cognito": True,
    }


def create_token(user_id: str, email: str, role: str) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "iat": datetime.datetime.utcnow(),
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=TOKEN_TTL_HOURS),
    }
    return jwt.encode(payload, SECRET, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    if COGNITO_USER_POOL_ID:
        try:
            return _decode_cognito(token)
        except Exception:
            pass
    return jwt.decode(token, SECRET, algorithms=[ALGORITHM])


def require_auth(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"error": "Missing or invalid Authorization header"}), 401
        token = auth_header.split(" ", 1)[1]
        try:
            g.user = decode_token(token)
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired"}), 401
        except jwt.InvalidTokenError as e:
            return jsonify({"error": f"Invalid token: {e}"}), 401
        return f(*args, **kwargs)

    return wrapper


def require_role(*roles):
    def decorator(f):
        @wraps(f)
        @require_auth
        def wrapper(*args, **kwargs):
            if g.user.get("role") not in roles:
                return jsonify({"error": "Forbidden: insufficient role"}), 403
            return f(*args, **kwargs)

        return wrapper

    return decorator
