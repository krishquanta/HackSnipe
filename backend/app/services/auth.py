import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Header, HTTPException, Query

from app.db import get_conn, utc_now_iso
from app.models import AuthUserOut

SESSION_TTL_DAYS = 7
PBKDF2_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        algo, salt_hex, hash_hex = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return hmac.compare_digest(actual, expected)


def create_session(conn, user_id: str) -> str:
    """Persist and return a new bearer session token for the given user."""
    token = secrets.token_urlsafe(32)
    now_dt = datetime.now(timezone.utc).replace(microsecond=0)
    expires_dt = now_dt + timedelta(days=SESSION_TTL_DAYS)
    conn.execute(
        "INSERT INTO auth_sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (token, user_id, now_dt.isoformat(), expires_dt.isoformat()),
    )
    return token


def _extract_token(authorization: str | None, token: str | None) -> str | None:
    if authorization:
        parts = authorization.strip().split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
            return parts[1].strip()
    if token and token.strip():
        return token.strip()
    return None


def resolve_session_user(raw_token: str) -> AuthUserOut | None:
    """Look up an active, unexpired session token and return its AuthUserOut."""
    now_iso = utc_now_iso()
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT a.id, a.email, s.expires_at
            FROM auth_sessions s
            JOIN auth_accounts a ON a.id = s.user_id
            WHERE s.token = ?
            """,
            (raw_token,),
        ).fetchone()
        if not row:
            return None
        if row["expires_at"] <= now_iso:
            conn.execute("DELETE FROM auth_sessions WHERE token = ?", (raw_token,))
            return None
        return AuthUserOut(id=row["id"], email=row["email"])


async def get_optional_user(
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> AuthUserOut | None:
    """Return the authenticated user if a valid token is provided, else None."""
    raw = _extract_token(authorization, token)
    if not raw:
        return None
    return resolve_session_user(raw)


async def get_current_user(
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> AuthUserOut:
    """Require a valid authenticated session token, raising 401 otherwise."""
    raw = _extract_token(authorization, token)
    if not raw:
        raise HTTPException(status_code=401, detail="Authentication required.")
    user = resolve_session_user(raw)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired session.")
    return user
