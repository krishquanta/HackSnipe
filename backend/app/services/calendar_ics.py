from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from icalendar import Alarm, Calendar, Event as IcsEvent


def _to_utc_datetime(val: Any, is_end: bool = False) -> datetime | None:
    """Normalize an icalendar date or datetime property value to UTC datetime."""
    if val is None:
        return None
    dt = getattr(val, "dt", val)
    if isinstance(dt, datetime):
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    if isinstance(dt, date):
        base = datetime.combine(dt, time.min, tzinfo=timezone.utc)
        return base
    return None


def parse_ics_bytes(ics_bytes: bytes) -> list[dict]:
    """Parse VEVENT blocks from an .ics file into UTC busy-block dicts."""
    cal = Calendar.from_ical(ics_bytes)
    blocks: list[dict] = []

    for component in cal.walk("VEVENT"):
        summary = str(component.get("SUMMARY", "Busy Commitment")).strip() or "Busy Commitment"
        dtstart = _to_utc_datetime(component.get("DTSTART"))
        if dtstart is None:
            continue

        dtend = _to_utc_datetime(component.get("DTEND"), is_end=True)
        if dtend is None:
            duration = component.get("DURATION")
            if duration is not None and hasattr(duration, "dt"):
                dtend = dtstart + duration.dt
            else:
                raw_start = getattr(component.get("DTSTART"), "dt", None)
                if isinstance(raw_start, date) and not isinstance(raw_start, datetime):
                    dtend = dtstart + timedelta(days=1)
                else:
                    dtend = dtstart + timedelta(hours=1)

        if dtend <= dtstart:
            continue

        blocks.append(
            {
                "summary": summary,
                "start_utc": dtstart.replace(microsecond=0).isoformat(),
                "end_utc": dtend.replace(microsecond=0).isoformat(),
            }
        )

    return blocks


def parse_iso_utc(iso_str: str) -> datetime:
    dt = datetime.fromisoformat(iso_str)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def find_conflicts(
    kickoff_iso: str, submission_iso: str, busy_blocks: list[dict]
) -> tuple[bool, str]:
    """Check closed-open interval overlap against user busy blocks."""
    ev_start = parse_iso_utc(kickoff_iso)
    ev_end = parse_iso_utc(submission_iso)
    overlapping: list[str] = []

    for blk in busy_blocks:
        b_start = parse_iso_utc(blk["start_utc"])
        b_end = parse_iso_utc(blk["end_utc"])
        if ev_start < b_end and b_start < ev_end:
            overlapping.append(blk["summary"])

    if overlapping:
        unique = list(dict.fromkeys(overlapping))
        return True, f"Overlaps with: {', '.join(unique[:3])}"
    return False, ""


def _add_alarm(vevent: IcsEvent, trigger_delta: timedelta, description: str) -> None:
    alarm = Alarm()
    alarm.add("action", "DISPLAY")
    alarm.add("description", description)
    alarm.add("trigger", trigger_delta)
    vevent.add_component(alarm)


def build_event_ics(event: dict) -> bytes:
    """Build an RFC 5545 .ics calendar containing Reg, Kickoff, and Submission milestones."""
    cal = Calendar()
    cal.add("prodid", "-//HackSnipe//Hackathon Copilot MVP//EN")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")

    title = event["title"]
    reg_dt = parse_iso_utc(event["reg_deadline"])
    kickoff_dt = parse_iso_utc(event["kickoff"])
    sub_dt = parse_iso_utc(event["submission_deadline"])

    now_utc = datetime.now(timezone.utc)
    desc_base = (
        f"Organizer: {event.get('organizer', '')}\n"
        f"Mode: {event.get('mode', '')} ({event.get('location', '')})\n"
        f"Prizes: {event.get('prizes', '')}\n"
        f"Registration: {event.get('registration_url', '')}"
    )

    milestones = [
        (
            f"{event['id']}-reg@hacksnipe.local",
            f"[HackSnipe] Reg Deadline: {title}",
            reg_dt - timedelta(minutes=30),
            reg_dt,
            [
                (timedelta(days=-3), f"3 days until {title} registration closes"),
                (timedelta(days=-1), f"24h until {title} registration closes"),
                (timedelta(hours=-3), f"3h left to register for {title}"),
            ],
        ),
        (
            f"{event['id']}-kickoff@hacksnipe.local",
            f"[HackSnipe] Kickoff: {title}",
            kickoff_dt,
            kickoff_dt + timedelta(hours=1),
            [(timedelta(hours=-1), f"{title} kicks off in 1 hour")],
        ),
        (
            f"{event['id']}-submit@hacksnipe.local",
            f"[HackSnipe] Submission Deadline: {title}",
            sub_dt - timedelta(hours=1),
            sub_dt,
            [
                (timedelta(hours=-24), f"24h left to submit {title}"),
                (timedelta(hours=-6), f"6h left to submit {title}"),
                (timedelta(hours=-1), f"Final hour to submit {title}!"),
            ],
        ),
    ]

    for uid, summary, start_dt, end_dt, alarms in milestones:
        ev = IcsEvent()
        ev.add("uid", uid)
        ev.add("dtstamp", now_utc)
        ev.add("summary", summary)
        ev.add("dtstart", start_dt)
        ev.add("dtend", end_dt)
        ev.add("location", event.get("location", "Online"))
        ev.add("description", desc_base)
        if event.get("url"):
            ev.add("url", event["url"])
        for delta, alarm_desc in alarms:
            _add_alarm(ev, delta, alarm_desc)
        cal.add_component(ev)

    return cal.to_ical()
