import uuid
from fastapi import APIRouter, Depends, Header, HTTPException, Query

from app.db import get_conn, utc_now_iso
from app.models import AuthCredentialsIn, AuthResponseOut, AuthUserOut
from app.services.auth import (
    _extract_token,
    create_session,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponseOut, status_code=201)
async def register(payload: AuthCredentialsIn) -> AuthResponseOut:
    """Create a new email/password account and return an active session token."""
    user_id = f"usr-{uuid.uuid4().hex[:12]}"
    now = utc_now_iso()
    pw_hash = hash_password(payload.password)

    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM auth_accounts WHERE email = ?", (payload.email,)
        ).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="An account with this email already exists.")

        conn.execute(
            "INSERT INTO auth_accounts (id, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (user_id, payload.email, pw_hash, now),
        )
        token = create_session(conn, user_id)

    return AuthResponseOut(token=token, user=AuthUserOut(id=user_id, email=payload.email))


@router.post("/login", response_model=AuthResponseOut)
async def login(payload: AuthCredentialsIn) -> AuthResponseOut:
    """Authenticate an existing user with email and password."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, email, password_hash FROM auth_accounts WHERE email = ?",
            (payload.email,),
        ).fetchone()
        if not row or not verify_password(payload.password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        token = create_session(conn, row["id"])
        user = AuthUserOut(id=row["id"], email=row["email"])

    return AuthResponseOut(token=token, user=user)


@router.post("/logout")
async def logout(
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> dict:
    """Invalidate the current session token if present."""
    raw = _extract_token(authorization, token)
    if raw:
        with get_conn() as conn:
            conn.execute("DELETE FROM auth_sessions WHERE token = ?", (raw,))
    return {"ok": True}


@router.get("/me", response_model=AuthUserOut)
async def me(current_user: AuthUserOut = Depends(get_current_user)) -> AuthUserOut:
    """Return the currently authenticated user."""
    return current_user
