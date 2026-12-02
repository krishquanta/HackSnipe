import json
import logging
import re
from datetime import datetime, timedelta, timezone
from html import unescape

import httpx

from app.db import get_conn

logger = logging.getLogger(__name__)

DEVPOST_URL = "https://devpost.com/api/hackathons?open_state[]=open&per_page=15"
DEVFOLIO_URL = "https://api.devfolio.co/api/search/hackathons"
_USER_AGENT = "HackSnipe/1.0 (+https://github.com/hacksnipe)"


def _strip_html(raw: str) -> str:
    text = re.sub(r"<[^>]+>", "", raw or "")
    return unescape(text).strip()


def _parse_usd_value(prize_text: str) -> int:
    usd = re.search(r"\$\s*([\d,]+)", prize_text)
    if usd:
        return int(usd.group(1).replace(",", ""))
    inr = re.search(r"(?:INR|Rs\.?|₹)\s*([\d,]+)", prize_text, re.IGNORECASE)
    if inr:
        return int(int(inr.group(1).replace(",", "")) / 85)
    return 0


def _parse_devpost_dates(
    period_str: str, time_left_str: str, now_utc: datetime
) -> tuple[str, str, str, str]:
    """Parse Devpost human date ranges into (reg_deadline, kickoff, submission_deadline, confidence)."""
    text = (period_str or "").strip()
    start_dt: datetime | None = None
    end_dt: datetime | None = None
    confidence = "medium"

    # Pattern 1: "Nov 20, 2026 - Jan 10, 2027"
    m_full = re.match(
        r"^([A-Za-z]+\s+\d{1,2},\s+\d{4})\s*[-–]\s*([A-Za-z]+\s+\d{1,2},\s+\d{4})$",
        text,
    )
    # Pattern 2: "Oct 30 - Dec 04, 2026"
    m_same_year = re.match(
        r"^([A-Za-z]+\s+\d{1,2})\s*[-–]\s*([A-Za-z]+\s+\d{1,2}),\s*(\d{4})$",
        text,
    )
    # Pattern 3: "Nov 15 - 17, 2026"
    m_same_month = re.match(
        r"^([A-Za-z]+)\s+(\d{1,2})\s*[-–]\s*(\d{1,2}),\s*(\d{4})$",
        text,
    )

    try:
        if m_full:
            start_dt = datetime.strptime(m_full.group(1), "%b %d, %Y").replace(tzinfo=timezone.utc)
            end_dt = datetime.strptime(m_full.group(2), "%b %d, %Y").replace(
                hour=23, minute=59, tzinfo=timezone.utc
            )
            confidence = "high"
        elif m_same_year:
            year = m_same_year.group(3)
            start_dt = datetime.strptime(f"{m_same_year.group(1)}, {year}", "%b %d, %Y").replace(
                tzinfo=timezone.utc
            )
            end_dt = datetime.strptime(f"{m_same_year.group(2)}, {year}", "%b %d, %Y").replace(
                hour=23, minute=59, tzinfo=timezone.utc
            )
            confidence = "high"
        elif m_same_month:
            month, d1, d2, year = m_same_month.groups()
            start_dt = datetime.strptime(f"{month} {d1}, {year}", "%b %d, %Y").replace(
                tzinfo=timezone.utc
            )
            end_dt = datetime.strptime(f"{month} {d2}, {year}", "%b %d, %Y").replace(
                hour=23, minute=59, tzinfo=timezone.utc
            )
            confidence = "high"
    except ValueError:
        start_dt = None
        end_dt = None

    if end_dt is None:
        days = 14
        m_days = re.search(r"(\d+)\s+day", time_left_str or "", re.IGNORECASE)
        m_months = re.search(r"(\d+)\s+month", time_left_str or "", re.IGNORECASE)
        m_hours = re.search(r"(\d+)\s+hour", time_left_str or "", re.IGNORECASE)
        if m_hours:
            end_dt = now_utc + timedelta(hours=max(1, int(m_hours.group(1))))
        elif m_days:
            end_dt = now_utc + timedelta(days=max(1, int(m_days.group(1))))
        elif m_months:
            end_dt = now_utc + timedelta(days=30 * max(1, int(m_months.group(1))))
        else:
            end_dt = now_utc + timedelta(days=days)
        start_dt = now_utc
        confidence = "medium"

    if start_dt is None:
        start_dt = now_utc

    reg_deadline = end_dt
    if reg_deadline <= now_utc:
        reg_deadline = now_utc + timedelta(days=3)

    return (
        reg_deadline.replace(microsecond=0).isoformat(),
        start_dt.replace(microsecond=0).isoformat(),
        reg_deadline.replace(microsecond=0).isoformat(),
        confidence,
    )


def normalize_devpost_item(item: dict, now_utc: datetime | None = None) -> dict | None:
    """Normalize a single Devpost API hackathon dict into HackSnipe's events schema."""
    now = now_utc or datetime.now(timezone.utc)
    if item.get("invite_only"):
        return None
    title = (item.get("title") or "").strip()
    url = (item.get("url") or "").strip()
    if not title or not url:
        return None

    loc = ((item.get("displayed_location") or {}).get("location") or "Online").strip()
    loc_low = loc.lower()
    if "online" in loc_low and len(loc_low) > 10:
        mode = "hybrid"
    elif "online" in loc_low:
        mode = "online"
    else:
        mode = "in-person"

    themes = [t.get("name", "").strip() for t in (item.get("themes") or []) if t.get("name")]
    prize_str = _strip_html(item.get("prize_amount") or "")
    prize_usd = _parse_usd_value(prize_str)
    other_prizes = (item.get("prizes_counts") or {}).get("other") or 0
    perks = [f"{other_prizes} Non-cash Prizes"] if other_prizes else []

    reg_deadline, kickoff, submission_deadline, confidence = _parse_devpost_dates(
        item.get("submission_period_dates", ""),
        item.get("time_left_to_submission", ""),
        now,
    )

    regs = item.get("registrations_count") or 0
    period = item.get("submission_period_dates") or "Open now"
    desc_parts = [f"Live Devpost hackathon ({period})."]
    if regs:
        desc_parts.append(f"{regs:,} participants registered.")
    if themes:
        desc_parts.append(f"Themes: {', '.join(themes[:5])}.")

    return {
        "id": f"devpost-{item['id']}",
        "title": title,
        "organizer": (item.get("organization_name") or "Devpost Community").strip(),
        "url": url,
        "registration_url": url,
        "is_mock": 0,
        "source": "devpost",
        "mode": mode,
        "location": loc,
        "themes": themes,
        "prizes": prize_str or "See Devpost page",
        "prize_value_usd": prize_usd,
        "perks": perks,
        "eligibility": {
            "student_only": False,
            "countries": ["Global"],
            "team_size_min": 1,
            "team_size_max": 4,
        },
        "description": " ".join(desc_parts),
        "reg_deadline": reg_deadline,
        "kickoff": kickoff,
        "submission_deadline": submission_deadline,
        "results_date": None,
        "timezone": "UTC",
        "confidence": confidence,
    }


def normalize_devfolio_item(src: dict, now_utc: datetime | None = None) -> dict | None:
    """Normalize a single Devfolio API _source dict into HackSnipe's events schema."""
    now = now_utc or datetime.now(timezone.utc)
    if src.get("private"):
        return None
    uuid = (src.get("uuid") or "").strip()
    name = (src.get("name") or "").strip()
    slug = (src.get("slug") or "").strip()
    if not uuid or not name or not slug:
        return None

    setting = src.get("hackathon_setting") or {}
    devfolio_url = f"https://{slug}.devfolio.co"
    reg_url = (setting.get("external_apply_url") or "").strip() or devfolio_url

    is_online = bool(src.get("is_online"))
    apply_mode = (src.get("apply_mode") or "").lower()
    if is_online:
        mode = "online"
    elif apply_mode == "both":
        mode = "hybrid"
    else:
        mode = "in-person"

    loc_parts = [p for p in (src.get("city"), src.get("country")) if p]
    location = ", ".join(loc_parts) if loc_parts else ("Online" if is_online else "TBA")

    raw_themes = src.get("themes") or src.get("hashtags") or []
    themes = [
        (t.get("name") if isinstance(t, dict) else str(t)).strip()
        for t in raw_themes
        if (t.get("name") if isinstance(t, dict) else str(t)).strip()
    ]

    # Extract organizer from hosted_by or top sponsor if available
    organizer = (src.get("hosted_by") or "").strip()
    if not organizer:
        tiers = src.get("sponsor_tiers") or []
        if tiers and tiers[0].get("sponsors"):
            organizer = (tiers[0]["sponsors"][0].get("name") or "").strip()
    if not organizer:
        organizer = "Devfolio Community"

    # Extract prizes if listed
    prizes_list = src.get("prizes") or []
    prize_usd = 0
    prize_str = ""
    if prizes_list:
        total = 0
        for p in prizes_list:
            amt = p.get("amount") or p.get("value") or 0
            if isinstance(amt, (int, float)):
                total += int(amt)
        if total > 0:
            prize_usd = total
            prize_str = f"${total:,}"

    starts_at = src.get("starts_at") or now.replace(microsecond=0).isoformat()
    ends_at = src.get("ends_at") or (now + timedelta(days=14)).replace(microsecond=0).isoformat()
    reg_ends_at = setting.get("reg_ends_at") or ends_at

    tagline = (src.get("tagline") or "").strip()
    desc_raw = (src.get("desc") or "").strip()
    description = tagline or (desc_raw[:260] + ("..." if len(desc_raw) > 260 else ""))
    if not description:
        description = f"Live Devfolio hackathon ({location})."

    return {
        "id": f"devfolio-{uuid[:12]}",
        "title": name,
        "organizer": organizer,
        "url": devfolio_url,
        "registration_url": reg_url,
        "is_mock": 0,
        "source": "devfolio",
        "mode": mode,
        "location": location,
        "themes": themes or ["Hackathon", "Building"],
        "prizes": prize_str or "See Devfolio page",
        "prize_value_usd": prize_usd,
        "perks": [],
        "eligibility": {
            "student_only": False,
            "women_only": bool(setting.get("women_only")),
            "team_size_min": int(src.get("team_min") or 1),
            "team_size_max": int(src.get("team_size") or 4),
        },
        "description": description,
        "reg_deadline": reg_ends_at,
        "kickoff": starts_at,
        "submission_deadline": ends_at,
        "results_date": setting.get("winner_announce_at"),
        "timezone": src.get("timezone") or "UTC",
        "confidence": "high",
    }


async def fetch_live_hackathons(limit_per_source: int = 12) -> list[dict]:
    """Fetch currently open hackathons from Devpost and Devfolio public APIs."""
    now_utc = datetime.now(timezone.utc)
    events: list[dict] = []

    async with httpx.AsyncClient(
        timeout=12.0,
        headers={"User-Agent": _USER_AGENT},
        follow_redirects=True,
    ) as client:
        # 1. Devpost
        try:
            resp = await client.get(
                f"https://devpost.com/api/hackathons?open_state[]=open&per_page={limit_per_source}"
            )
            resp.raise_for_status()
            for item in resp.json().get("hackathons", []):
                norm = normalize_devpost_item(item, now_utc=now_utc)
                if norm:
                    events.append(norm)
        except Exception as exc:
            logger.warning("Devpost live fetch failed: %s", exc)

        # 2. Devfolio
        try:
            resp = await client.post(
                DEVFOLIO_URL,
                json={"type": "application_open", "from": 0, "size": limit_per_source},
            )
            resp.raise_for_status()
            hits = (resp.json().get("hits") or {}).get("hits") or []
            for hit in hits:
                src = hit.get("_source") or {}
                norm = normalize_devfolio_item(src, now_utc=now_utc)
                if norm:
                    events.append(norm)
        except Exception as exc:
            logger.warning("Devfolio live fetch failed: %s", exc)

    return events


def upsert_live_events(
    events: list[dict],
    replace_fake_seeds: bool = True,
    db_path: str | None = None,
) -> int:
    """Persist fetched live hackathons into SQLite, optionally pruning placeholder seed rows."""
    if not events:
        return 0

    with get_conn(db_path) as conn:
        if replace_fake_seeds:
            conn.execute("DELETE FROM events WHERE source = 'seed' AND is_mock = 0")

        for ev in events:
            conn.execute(
                """
                INSERT INTO events (
                    id, title, organizer, url, registration_url, is_mock, source,
                    mode, location, themes_json, prizes, prize_value_usd, perks_json,
                    eligibility_json, description,
                    reg_deadline, kickoff, submission_deadline, results_date, timezone, confidence
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    organizer = excluded.organizer,
                    url = excluded.url,
                    registration_url = excluded.registration_url,
                    mode = excluded.mode,
                    location = excluded.location,
                    themes_json = excluded.themes_json,
                    prizes = excluded.prizes,
                    prize_value_usd = excluded.prize_value_usd,
                    perks_json = excluded.perks_json,
                    eligibility_json = excluded.eligibility_json,
                    description = excluded.description,
                    reg_deadline = excluded.reg_deadline,
                    kickoff = excluded.kickoff,
                    submission_deadline = excluded.submission_deadline,
                    results_date = excluded.results_date,
                    timezone = excluded.timezone,
                    confidence = excluded.confidence
                """,
                (
                    ev["id"],
                    ev["title"],
                    ev["organizer"],
                    ev["url"],
                    ev["registration_url"],
                    ev["is_mock"],
                    ev["source"],
                    ev["mode"],
                    ev["location"],
                    json.dumps(ev["themes"]),
                    ev["prizes"],
                    int(ev["prize_value_usd"]),
                    json.dumps(ev["perks"]),
                    json.dumps(ev["eligibility"]),
                    ev["description"],
                    ev["reg_deadline"],
                    ev["kickoff"],
                    ev["submission_deadline"],
                    ev["results_date"],
                    ev["timezone"],
                    ev["confidence"],
                ),
            )
    return len(events)


async def sync_live_hackathons(
    limit_per_source: int = 12,
    replace_fake_seeds: bool = True,
    db_path: str | None = None,
) -> dict:
    """Fetch live hackathons from external platforms and upsert them into SQLite."""
    events = await fetch_live_hackathons(limit_per_source=limit_per_source)
    count = upsert_live_events(
        events, replace_fake_seeds=replace_fake_seeds, db_path=db_path
    )
    sources = sorted({ev["source"] for ev in events})
    return {"synced_count": count, "sources": sources}
