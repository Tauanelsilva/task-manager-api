import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 120_000)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt_hex, digest_hex = stored.split(":")
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt_hex), 120_000
    )
    return hmac.compare_digest(digest.hex(), digest_hex)


def _secret() -> str:
    return os.environ.get("TASKS_JWT_SECRET", "dev-only-change-me")


def create_token(user_id: int, email: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "email": email, "exp": now + timedelta(hours=8)}
    return jwt.encode(payload, _secret(), algorithm="HS256")


def read_token(token: str) -> dict:
    return jwt.decode(token, _secret(), algorithms=["HS256"])
