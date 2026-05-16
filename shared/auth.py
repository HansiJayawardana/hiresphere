"""JWT auth — local HS256 or AWS Cognito RS256 (User Pool)."""
import datetime
from functools import wraps

import jwt
import requests
from flask import g, jsonify, request

from config import COGNITO_CLIENT_ID, COGNITO_REGION, COGNITO_USER_POOL_ID, JWT_SECRET, USER_SERVICE_URL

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


def enrich_user_from_profile(user: dict) -> dict:
    """Resolve DB role/id — Cognito ID tokens lack custom:role."""
    uid = user.get("sub") or user.get("id")
    if not uid:
        return user
    try:
        params = {}
        if user.get("email"):
            params["email"] = user["email"]
        r = requests.get(
            f"{USER_SERVICE_URL}/internal/users/{uid}/brief",
            params=params,
            timeout=3,
        )
        if r.status_code == 200:
            brief = r.json()
            if brief.get("role"):
                user["role"] = brief["role"]
            if brief.get("id"):
                user["sub"] = str(brief["id"])
            if brief.get("email"):
                user["email"] = brief["email"]
    except Exception:
        pass
    if not user.get("role"):
        user["role"] = "candidate"
    return user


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
    """Decode JWT: Cognito ID/access tokens use RS256; API login uses HS256."""
    try:
        header = jwt.get_unverified_header(token)
    except jwt.DecodeError as e:
        raise jwt.InvalidTokenError(str(e)) from e

    alg = header.get("alg")

    if alg == "RS256":
        if not COGNITO_USER_POOL_ID:
            raise jwt.InvalidTokenError("RS256 token but Cognito pool is not configured on server")
        return _decode_cognito(token)

    if alg == "HS256":
        payload = jwt.decode(token, SECRET, algorithms=[ALGORITHM])
        if not payload.get("role") and payload.get("custom:role"):
            payload["role"] = payload["custom:role"]
        return payload

    raise jwt.InvalidTokenError(f"Unsupported token algorithm: {alg}")


def require_auth(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"error": "Missing or invalid Authorization header"}), 401
        token = auth_header.split(" ", 1)[1]
        try:
            g.user = enrich_user_from_profile(decode_token(token))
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
            role = (g.user.get("role") or "candidate").lower().strip()
            allowed = {r.lower() for r in roles}
            if role not in allowed:
                return jsonify({"error": "Forbidden: insufficient role"}), 403
            return f(*args, **kwargs)

        return wrapper

    return decorator
