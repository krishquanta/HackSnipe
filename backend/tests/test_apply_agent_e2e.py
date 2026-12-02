import asyncio
import socket

import httpx
import pytest
import pytest_asyncio
import uvicorn

from app.config import settings
from app.db import init_db
from app.main import app
from app.services.form_mapper import DraftedAnswersPayload


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest_asyncio.fixture
async def live_server(tmp_path, monkeypatch):
    port = _free_port()
    db_file = str(tmp_path / "e2e.db")
    monkeypatch.setattr(settings, "db_path", db_file)
    monkeypatch.setattr(settings, "headless", True)
    monkeypatch.setattr(settings, "mock_form_base_url", f"http://127.0.0.1:{port}/mock-form")

    async def fake_gen(model, prompt, schema_cls, system_instruction="", thinking_level="low"):
        return DraftedAnswersPayload(
            answers={
                "track": "AI Agents",
                "why_join": "Building human-in-the-loop browser agents with Python and React.",
                "proud_project": "Built an automated testing harness using Playwright and FastAPI.",
                "tshirt_size": "NEEDS_USER_INPUT",
            }
        )

    monkeypatch.setattr("app.services.form_mapper.gemini_service.generate_structured", fake_gen)
    init_db(db_file)

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    serve_task = asyncio.create_task(server.serve())

    base_url = f"http://127.0.0.1:{port}"
    async with httpx.AsyncClient() as probe:
        for _ in range(50):
            try:
                r = await probe.get(f"{base_url}/api/health", timeout=1.0)
                if r.status_code == 200:
                    break
            except Exception:
                await asyncio.sleep(0.1)
        else:
            raise RuntimeError("Uvicorn test server did not start in time")

    yield base_url
    server.should_exit = True
    await serve_task


@pytest.mark.asyncio
async def test_mock_form_happy_path_pause_edit_and_submit(live_server):
    async with httpx.AsyncClient(base_url=live_server, timeout=20.0) as client:
        reg = await client.post(
            "/api/auth/register",
            json={"email": "alex@example.edu", "password": "password123"},
        )
        assert reg.status_code == 201
        client.headers["Authorization"] = f"Bearer {reg.json()['token']}"

        # 1. Save profile
        prof_resp = await client.put(
            "/api/profile",
            json={
                "name": "Alex Dev",
                "email": "alex@example.edu",
                "college": "IIT Test",
                "grad_year": "2027",
                "skills": ["Python", "Playwright", "React"],
                "interests": ["AI Agents"],
                "links": {"github": "https://github.com/alexdev"},
            },
        )
        assert prof_resp.status_code == 200

        # 2. Start Playwright apply on mock summit
        start_resp = await client.post(
            "/api/applications/start",
            json={"event_id": "evt-mock-summit"},
        )
        assert start_resp.status_code == 202
        app_id = start_resp.json()["id"]

        # 3. Poll until awaiting_approval
        app_data = None
        for _ in range(80):
            r = await client.get(f"/api/applications/{app_id}")
            app_data = r.json()
            if app_data["status"] in ("awaiting_approval", "failed"):
                break
            await asyncio.sleep(0.25)

        assert app_data is not None
        assert app_data["status"] == "awaiting_approval", app_data.get("stop_reason")
        assert app_data["drafted_answers"]["full_name"] == "Alex Dev"
        assert app_data["drafted_answers"]["tshirt_size"] == "M"

        # 4. Approve without consent_confirmed -> rejected 400
        edited = dict(app_data["drafted_answers"])
        edited["tshirt_size"] = "L"
        bad_approve = await client.post(
            f"/api/applications/{app_id}/approve",
            json={"final_answers": edited, "consent_confirmed": False},
        )
        assert bad_approve.status_code == 400

        # 5. Approve with consent_confirmed=True -> submitted
        ok_approve = await client.post(
            f"/api/applications/{app_id}/approve",
            json={"final_answers": edited, "consent_confirmed": True},
        )
        assert ok_approve.status_code == 200

        final_data = None
        for _ in range(40):
            r = await client.get(f"/api/applications/{app_id}")
            final_data = r.json()
            if final_data["status"] in ("submitted", "failed"):
                break
            await asyncio.sleep(0.25)

        assert final_data is not None
        assert final_data["status"] == "submitted", final_data.get("stop_reason")
        assert any(entry["step"] == "submitted" for entry in final_data["log"])


@pytest.mark.asyncio
async def test_mock_form_captcha_stop_condition_and_resume(live_server):
    async with httpx.AsyncClient(base_url=live_server, timeout=20.0) as client:
        reg = await client.post(
            "/api/auth/register",
            json={"email": "alex-captcha@example.edu", "password": "password123"},
        )
        assert reg.status_code == 201
        client.headers["Authorization"] = f"Bearer {reg.json()['token']}"

        await client.put(
            "/api/profile",
            json={
                "name": "Alex Dev",
                "email": "alex@example.edu",
                "college": "IIT Test",
            },
        )
        start_resp = await client.post(
            "/api/applications/start",
            json={"event_id": "evt-mock-summit", "simulate_captcha": True},
        )
        assert start_resp.status_code == 202
        app_id = start_resp.json()["id"]

        app_data = None
        for _ in range(60):
            r = await client.get(f"/api/applications/{app_id}")
            app_data = r.json()
            if app_data["status"] in ("needs_human", "failed"):
                break
            await asyncio.sleep(0.25)

        assert app_data is not None
        assert app_data["status"] == "needs_human"
        assert "CAPTCHA" in app_data["stop_reason"]

        # Simulate human solving CAPTCHA in the live Playwright tab and calling /resume
        from app.services.apply_agent import agent_manager

        session = agent_manager.sessions[app_id]
        await session.page.locator("#captcha-human-check").check()
        res_resp = await client.post(f"/api/applications/{app_id}/resume")
        assert res_resp.status_code == 200

        resumed_data = None
        for _ in range(80):
            r = await client.get(f"/api/applications/{app_id}")
            resumed_data = r.json()
            if resumed_data["status"] in ("awaiting_approval", "failed"):
                break
            await asyncio.sleep(0.25)

        assert resumed_data is not None
        assert resumed_data["status"] == "awaiting_approval", resumed_data.get("stop_reason")

        cancel_resp = await client.post(f"/api/applications/{app_id}/cancel")
        assert cancel_resp.status_code == 200
        assert cancel_resp.json()["status"] == "cancelled"


@pytest.mark.asyncio
async def test_offline_mode_routes_external_event_to_local_form_and_toggles(live_server):
    async with httpx.AsyncClient(base_url=live_server, timeout=20.0) as client:
        # Default mode is offline
        health = await client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["online_mode"] is False

        mode_get = await client.get("/api/mode")
        assert mode_get.status_code == 200
        assert mode_get.json()["online"] is False

        # Sync is blocked in offline mode
        sync_resp = await client.post("/api/events/sync")
        assert sync_resp.status_code == 400

        # Register and create profile
        reg = await client.post(
            "/api/auth/register",
            json={"email": "offline-demo@example.edu", "password": "password123"},
        )
        assert reg.status_code == 201
        client.headers["Authorization"] = f"Bearer {reg.json()['token']}"

        await client.put(
            "/api/profile",
            json={
                "name": "Offline Demo",
                "email": "offline-demo@example.edu",
                "college": "Demo Univ",
                "skills": ["Python"],
            },
        )

        # Start apply on an external/non-mock event -> should route to local /mock-form in offline mode
        start_resp = await client.post(
            "/api/applications/start",
            json={"event_id": "evt-real-form-demo"},
        )
        assert start_resp.status_code == 202
        app_id = start_resp.json()["id"]

        app_data = None
        for _ in range(80):
            r = await client.get(f"/api/applications/{app_id}")
            app_data = r.json()
            if app_data["status"] in ("awaiting_approval", "failed"):
                break
            await asyncio.sleep(0.25)

        assert app_data is not None
        assert app_data["status"] == "awaiting_approval", app_data.get("stop_reason")
        assert app_data["is_mock"] is True
        assert any(entry["step"] == "offline_route" for entry in app_data["log"])

        # Cancel cleanly
        await client.post(f"/api/applications/{app_id}/cancel")

        # Toggle online mode ON and back OFF
        on_resp = await client.post("/api/mode", json={"online": True})
        assert on_resp.status_code == 200
        assert on_resp.json()["online"] is True

        off_resp = await client.post("/api/mode", json={"online": False})
        assert off_resp.status_code == 200
        assert off_resp.json()["online"] is False
