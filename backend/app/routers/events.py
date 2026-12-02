from fastapi import APIRouter, Depends, HTTPException, Query

from app.config import settings
from app.models import AuthUserOut, EventWithMatch
from app.services.auth import get_current_user, get_optional_user
from app.services.live_hackathons import sync_live_hackathons
from app.services.matcher import list_events_with_matches, recompute_matches

router = APIRouter(tags=["events"])


@router.get("/api/events", response_model=list[EventWithMatch])
async def get_events(
    mode: str | None = Query(default=None),
    hide_conflicts: bool = Query(default=False),
    best_pick_only: bool = Query(default=False),
    solo_only: bool = Query(default=True),
    current_user: AuthUserOut | None = Depends(get_optional_user),
) -> list[EventWithMatch]:
    return list_events_with_matches(
        user_id=current_user.id if current_user else "__anonymous__",
        mode=mode,
        hide_conflicts=hide_conflicts,
        best_pick_only=best_pick_only,
        solo_only=solo_only,
    )


@router.post("/api/events/sync", response_model=dict)
async def post_sync_events(
    current_user: AuthUserOut | None = Depends(get_optional_user),
) -> dict:
    if not settings.online_mode:
        raise HTTPException(
            status_code=400,
            detail="Offline mode is active. Switch to Online Mode to sync live hackathons.",
        )
    res = await sync_live_hackathons(replace_fake_seeds=True)
    if current_user:
        try:
            await recompute_matches(user_id=current_user.id)
        except ValueError:
            # User hasn't completed onboarding profile yet
            pass
    return res


@router.post("/api/matches/recompute", response_model=list[EventWithMatch])
async def post_recompute_matches(
    current_user: AuthUserOut = Depends(get_current_user),
) -> list[EventWithMatch]:
    try:
        return await recompute_matches(user_id=current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
