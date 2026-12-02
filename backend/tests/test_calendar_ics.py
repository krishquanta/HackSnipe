from datetime import datetime, timedelta, timezone
from icalendar import Calendar

from app.services.calendar_ics import build_event_ics, find_conflicts, parse_ics_bytes


def test_parse_ics_handles_all_day_and_timezone_events():
    ics = b"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Test//Test//EN
BEGIN:VEVENT
UID:all-day-1
DTSTART;VALUE=DATE:20261205
SUMMARY:All Day Exam
END:VEVENT
BEGIN:VEVENT
UID:tz-1
DTSTART;TZID=Asia/Kolkata:20261206T140000
DTEND;TZID=Asia/Kolkata:20261206T160000
SUMMARY:Lab Review
END:VEVENT
END:VCALENDAR
"""
    blocks = parse_ics_bytes(ics)
    assert len(blocks) == 2
    assert blocks[0]["summary"] == "All Day Exam"
    assert blocks[0]["start_utc"] == "2026-12-05T00:00:00+00:00"
    assert blocks[0]["end_utc"] == "2026-12-06T00:00:00+00:00"
    # 14:00 IST == 08:30 UTC
    assert blocks[1]["start_utc"] == "2026-12-06T08:30:00+00:00"
    assert blocks[1]["end_utc"] == "2026-12-06T10:30:00+00:00"


def test_find_conflicts_overlap_and_boundary():
    busy = [
        {
            "summary": "Midterm",
            "start_utc": "2026-12-10T10:00:00+00:00",
            "end_utc": "2026-12-10T12:00:00+00:00",
        }
    ]
    # Overlapping
    has_conf, summary = find_conflicts(
        "2026-12-10T09:00:00+00:00", "2026-12-10T11:00:00+00:00", busy
    )
    assert has_conf is True
    assert "Midterm" in summary

    # Touching boundary (end == start) -> no overlap
    has_conf2, summary2 = find_conflicts(
        "2026-12-10T12:00:00+00:00", "2026-12-10T18:00:00+00:00", busy
    )
    assert has_conf2 is False
    assert summary2 == ""


def test_build_event_ics_creates_three_milestones_with_valarms():
    now = datetime.now(timezone.utc).replace(microsecond=0)
    ev = {
        "id": "evt-test",
        "title": "Test Hack",
        "organizer": "Org",
        "url": "https://example.org",
        "registration_url": "https://example.org/reg",
        "mode": "online",
        "location": "Online",
        "prizes": "$5,000",
        "reg_deadline": (now + timedelta(days=5)).isoformat(),
        "kickoff": (now + timedelta(days=7)).isoformat(),
        "submission_deadline": (now + timedelta(days=9)).isoformat(),
    }
    raw = build_event_ics(ev)
    cal = Calendar.from_ical(raw)
    vevents = [c for c in cal.walk("VEVENT")]
    assert len(vevents) == 3
    alarms = [c for c in cal.walk("VALARM")]
    assert len(alarms) == 7
