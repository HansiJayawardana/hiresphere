"""HTTP helpers for inter-service calls with timeouts."""
import requests

from config import NOTIFICATION_SERVICE_URL, USER_SERVICE_URL


def notify(event: str, **payload):
    try:
        requests.post(
            f"{NOTIFICATION_SERVICE_URL}/internal/notify",
            json={"event": event, **payload},
            timeout=3,
        )
    except Exception:
        pass


def get_user_email(user_id: str) -> str:
    try:
        r = requests.get(
            f"{USER_SERVICE_URL}/internal/users/{user_id}/email",
            timeout=2,
        )
        if r.ok:
            return r.json().get("email", "")
    except Exception:
        pass
    return ""
