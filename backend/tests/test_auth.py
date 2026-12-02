import httpx
import pytest
import pytest_asyncio

from app.config import settings
from app.db import init_db
from app.main import app


@pytest_asyncio.fixture
async def auth_client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "auth_test.db")
    monkeypatch.setattr(settings, "db_path", db_file)
    init_db(db_file)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.mark.asyncio
async def test_register_login_me_and_logout(auth_client: httpx.AsyncClient):
    # Public events endpoint works without auth
    ev_resp = await auth_client.get("/api/events")
    assert ev_resp.status_code == 200

    # Protected endpoints require auth
    assert (await auth_client.get("/api/profile")).status_code == 401
    assert (await auth_client.get("/api/calendar/busy")).status_code == 401
    assert (await auth_client.get("/api/applications")).status_code == 401

    # Register succeeds immediately without email verification
    reg = await auth_client.post(
        "/api/auth/register",
        json={"email": "Alice@Example.com", "password": "secret123"},
    )
    assert reg.status_code == 201
    reg_data = reg.json()
    assert reg_data["user"]["email"] == "alice@example.com"
    token = reg_data["token"]

    # Duplicate email rejected
    dup = await auth_client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "secret123"},
    )
    assert dup.status_code == 409

    # /api/auth/me works with Bearer token
    me = await auth_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # Wrong password rejected
    bad_login = await auth_client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    # Valid login issues a working token
    good_login = await auth_client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "secret123"},
    )
    assert good_login.status_code == 200
    login_token = good_login.json()["token"]

    # Logout invalidates token
    logout = await auth_client.post(
        "/api/auth/logout",
        headers={"Authorization": f"Bearer {login_token}"},
    )
    assert logout.status_code == 200
    me_after = await auth_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {login_token}"},
    )
    assert me_after.status_code == 401


@pytest.mark.asyncio
async def test_per_user_profile_isolation(auth_client: httpx.AsyncClient):
    r1 = await auth_client.post(
        "/api/auth/register",
        json={"email": "user1@example.com", "password": "password123"},
    )
    r2 = await auth_client.post(
        "/api/auth/register",
        json={"email": "user2@example.com", "password": "password123"},
    )
    t1 = {"Authorization": f"Bearer {r1.json()['token']}"}
    t2 = {"Authorization": f"Bearer {r2.json()['token']}"}

    save1 = await auth_client.put(
        "/api/profile",
        headers=t1,
        json={"name": "User One", "email": "user1@example.com"},
    )
    assert save1.status_code == 200

    # User 2 does not see User 1's profile
    prof2 = await auth_client.get("/api/profile", headers=t2)
    assert prof2.status_code == 404

    prof1 = await auth_client.get("/api/profile", headers=t1)
    assert prof1.status_code == 200
    assert prof1.json()["name"] == "User One"
