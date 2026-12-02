import pytest
from pydantic import ValidationError

from app.db import init_db
from app.models import Links, UserProfileIn
from app.services.matcher import (
    _keyword_fallback_score,
    list_events_with_matches,
    recompute_matches,
    resolve_overlapping_picks,
)


def test_resolve_overlapping_picks_prefers_higher_prize_pool_and_perks():
    ev_small = {
        "id": "ev-small",
        "title": "Small Weekend Hack",
        "kickoff": "2026-12-10T09:00:00+00:00",
        "submission_deadline": "2026-12-12T18:00:00+00:00",
        "prizes": "$5,000",
        "prize_value_usd": 5000,
        "perks": [],
    }
    ev_big_perks = {
        "id": "ev-big-perks",
        "title": "Hardware & GPU Hack",
        "kickoff": "2026-12-10T12:00:00+00:00",
        "submission_deadline": "2026-12-12T20:00:00+00:00",
        "prizes": "$5,000 + Hardware Kits & Free GPUs",
        "prize_value_usd": 5000,
        "perks": ["Free Hardware Kit", "A100 GPU Credits", "Swag Hoodie"],
    }
    picks = resolve_overlapping_picks(
        [ev_small, ev_big_perks],
        {"ev-small": (90, "fit"), "ev-big-perks": (82, "fit")},
    )
    assert picks["ev-big-perks"][0] is True
    assert "Best prize/goods" in picks["ev-big-perks"][1]
    assert picks["ev-small"][0] is False
    assert "Hardware & GPU Hack" in picks["ev-small"][1]


def test_profile_rejects_whitespace_only_name_and_email():
    with pytest.raises(ValidationError):
        UserProfileIn(name="   ", email="alex@example.edu")
    with pytest.raises(ValidationError):
        UserProfileIn(name="Alex", email="   ")


def test_keyword_fallback_uses_word_boundaries():
    ev = {
        "title": "Hackathon Builder",
        "mode": "online",
        "themes": ["Web"],
        "description": "Build a browser app",
    }
    profile = UserProfileIn(
        name="Alex",
        email="alex@example.edu",
        skills=["C", "R"],
    )
    score, reason = _keyword_fallback_score(ev, profile)
    assert score == 48
    assert "fallback)" in reason


@pytest.mark.asyncio
async def test_matcher_filters_expired_and_joins_conflicts(tmp_path, monkeypatch):
    db_file = str(tmp_path / "matcher_test.db")
    monkeypatch.setattr("app.config.settings.db_path", db_file)
    init_db(db_file)

    # Pre-onboarding returns active events with match=None and excludes expired sample
    pre_events = list_events_with_matches(db_path=db_file)
    ids_pre = {e.id for e in pre_events}
    assert "evt-mock-summit" in ids_pre
    assert "evt-expired-sample" not in ids_pre
    assert all(e.match is None for e in pre_events)

    # Insert profile + demo busy block, mock Gemini scorer to ensure deterministic test
    from app.config import settings
    from app.models import AuthUserOut
    from app.routers.profile import upsert_profile
    from app.routers.calendar import seed_demo_busy_blocks

    test_user = AuthUserOut(id=settings.default_user_id, email="alex@example.edu")
    await upsert_profile(
        UserProfileIn(
            name="Alex Dev",
            email="alex@example.edu",
            college="IIT Test",
            grad_year="2027",
            skills=["Python", "PyTorch", "FastAPI"],
            interests=["AI Agents", "Developer Tools"],
            mode_pref="online",
            links=Links(github="https://github.com/alex"),
        ),
        current_user=test_user,
    )
    await seed_demo_busy_blocks(current_user=test_user)

    async def fake_score_batch(batch, profile):
        return {ev["id"]: (85, f"Matched {ev['title']}") for ev in batch}

    monkeypatch.setattr("app.services.matcher._score_batch_with_gemini", fake_score_batch)

    ranked = await recompute_matches(db_path=db_file)
    ids_ranked = {e.id for e in ranked}
    # mode_pref=online excludes hybrid/in-person events and expired event
    assert "evt-mock-summit" in ids_ranked
    assert "evt-fintech-upi" not in ids_ranked
    assert "evt-expired-sample" not in ids_ranked

    real_demo = next(e for e in ranked if e.id == "evt-real-form-demo")
    assert real_demo.match is not None
    assert real_demo.match.has_conflict is True
    assert "Midterm Exam" in real_demo.match.conflict_summary
    assert real_demo.match.is_best_reward_pick is True

    best_only = list_events_with_matches(best_pick_only=True, db_path=db_file)
    best_ids = {e.id for e in best_only}
    assert "evt-real-form-demo" in best_ids
    assert "evt-pytorch-vision" not in best_ids


def test_solo_only_filter_excludes_team_required_events(tmp_path):
    db_file = str(tmp_path / "solo_filter.db")
    init_db(db_file)

    solo_events = list_events_with_matches(solo_only=True, db_path=db_file)
    solo_ids = {e.id for e in solo_events}
    # evt-campus-india-hybrid has team_size_min=2, so excluded when solo_only=True
    assert "evt-campus-india-hybrid" not in solo_ids
    assert "evt-mock-summit" in solo_ids

    all_events = list_events_with_matches(solo_only=False, db_path=db_file)
    all_ids = {e.id for e in all_events}
    assert "evt-campus-india-hybrid" in all_ids
