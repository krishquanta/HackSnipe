from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db import init_db
from app.models import ModeUpdateIn
from app.routers import applications, auth, calendar, events, mock_form, profile
from app.services.apply_agent import agent_manager
from app.services.gemini_client import gemini_service
from app.services.live_hackathons import sync_live_hackathons

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if settings.online_mode:
        try:
            res = await sync_live_hackathons(replace_fake_seeds=True)
            logger.info("Synced %s live hackathons on startup (%s)", res["synced_count"], res["sources"])
        except Exception as exc:
            logger.warning("Startup live hackathon sync skipped: %s", exc)
    else:
        logger.info("Offline mode active on startup; skipping live hackathon sync.")
    yield
    await agent_manager.shutdown_all()


app = FastAPI(title="HackSnipe API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(events.router)
app.include_router(calendar.router)
app.include_router(applications.router)
app.include_router(mock_form.router)


@app.get("/api/health")
async def health() -> dict:
    return {
        "status": "ok",
        "gemini_configured": gemini_service.is_configured(),
        "online_mode": settings.online_mode,
    }


@app.get("/api/mode")
async def get_mode() -> dict:
    return {"online": settings.online_mode}


@app.post("/api/mode")
async def set_mode(payload: ModeUpdateIn) -> dict:
    settings.online_mode = payload.online
    return {"online": settings.online_mode}
