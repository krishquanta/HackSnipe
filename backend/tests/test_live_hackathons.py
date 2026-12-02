from datetime import datetime, timezone

from app.db import get_conn, init_db
from app.services.live_hackathons import (
    normalize_devfolio_item,
    normalize_devpost_item,
    upsert_live_events,
)


def test_normalize_devpost_item_parses_prizes_dates_and_mode():
    now = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
    raw = {
        "id": 31667,
        "title": "Kiroween 2026",
        "displayed_location": {"icon": "globe", "location": "Online"},
        "url": "https://kiroween.devpost.com/",
        "time_left_to_submission": "14 days left",
        "submission_period_dates": "Oct 30 - Dec 04, 2026",
        "themes": [{"id": 6, "name": "Machine Learning/AI"}],
        "prize_amount": "$<span data-currency-value>100,000</span>",
        "prizes_counts": {"cash": 15, "other": 2},
        "registrations_count": 19595,
        "organization_name": "Kiro",
        "invite_only": False,
    }
    ev = normalize_devpost_item(raw, now_utc=now)
    assert ev is not None
    assert ev["id"] == "devpost-31667"
    assert ev["source"] == "devpost"
    assert ev["mode"] == "online"
    assert ev["prizes"] == "$100,000"
    assert ev["prize_value_usd"] == 100000
    assert ev["perks"] == ["2 Non-cash Prizes"]
    assert ev["reg_deadline"] == "2026-12-04T23:59:00+00:00"
    assert ev["confidence"] == "high"


def test_normalize_devfolio_item_handles_modes_and_urls():
    now = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
    raw = {
        "uuid": "cdf2af90c090403a9db2f0162a99b687",
        "name": "Founders' House Kolkata",
        "slug": "founders-house-kolkata",
        "is_online": False,
        "apply_mode": "both",
        "city": "Kolkata",
        "country": "India",
        "starts_at": "2026-12-01T10:00:00+00:00",
        "ends_at": "2026-12-03T18:00:00+00:00",
        "timezone": "Asia/Calcutta",
        "team_min": 2,
        "team_size": 4,
        "tagline": "Build. Validate. Launch.",
        "hackathon_setting": {
            "reg_ends_at": "2026-11-29T18:30:00+00:00",
            "women_only": False,
            "external_apply_url": None,
        },
        "sponsor_tiers": [{"sponsors": [{"name": "AIC TECHNO"}]}],
    }
    ev = normalize_devfolio_item(raw, now_utc=now)
    assert ev is not None
    assert ev["id"] == "devfolio-cdf2af90c090"
    assert ev["source"] == "devfolio"
    assert ev["mode"] == "hybrid"
    assert ev["location"] == "Kolkata, India"
    assert ev["url"] == "https://founders-house-kolkata.devfolio.co"
    assert ev["registration_url"] == "https://founders-house-kolkata.devfolio.co"
    assert ev["organizer"] == "AIC TECHNO"


def test_upsert_live_events_replaces_fake_seeds_and_keeps_mock_demo(tmp_path):
    db_file = str(tmp_path / "live_sync.db")
    init_db(db_file)

    live_ev = normalize_devpost_item(
        {
            "id": 99999,
            "title": "Real Live Hackathon",
            "displayed_location": {"location": "Online"},
            "url": "https://real-live.devpost.com/",
            "submission_period_dates": "Nov 20 - Dec 20, 2026",
            "themes": [{"name": "AI"}],
            "prize_amount": "$5,000",
            "organization_name": "Real Org",
        },
        now_utc=datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc),
    )
    assert live_ev is not None

    count = upsert_live_events([live_ev], replace_fake_seeds=True, db_path=db_file)
    assert count == 1

    with get_conn(db_file) as conn:
        rows = conn.execute("SELECT id, source, is_mock FROM events").fetchall()
        by_id = {r["id"]: (r["source"], r["is_mock"]) for r in rows}

    assert "devpost-99999" in by_id
    assert "evt-mock-summit" in by_id
    # Fake example.org seed events were pruned
    assert "evt-pytorch-vision" not in by_id
