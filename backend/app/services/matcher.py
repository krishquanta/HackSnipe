from collections import deque
import json
import logging
import re
from datetime import datetime, timezone
from pydantic import BaseModel, Field

from app.config import settings
from app.db import get_conn, utc_now_iso
from app.models import EventWithMatch, MatchOut, UserProfileIn
from app.services.calendar_ics import find_conflicts, parse_iso_utc
from app.services.gemini_client import gemini_service

logger = logging.getLogger(__name__)


class ScoredEventItem(BaseModel):
    event_id: str
    score: int = Field(ge=0, le=100)
    reason: str


class BatchScoreResult(BaseModel):
    results: list[ScoredEventItem]


def _row_to_event_dict(row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "organizer": row["organizer"],
        "url": row["url"],
        "registration_url": row["registration_url"],
        "is_mock": bool(row["is_mock"]),
        "source": row["source"],
        "mode": row["mode"],
        "location": row["location"],
        "themes": json.loads(row["themes_json"]),
        "prizes": row["prizes"],
        "prize_value_usd": int(row["prize_value_usd"] or 0),
        "perks": json.loads(row["perks_json"] or "[]"),
        "eligibility": json.loads(row["eligibility_json"]),
        "description": row["description"],
        "reg_deadline": row["reg_deadline"],
        "kickoff": row["kickoff"],
        "submission_deadline": row["submission_deadline"],
        "results_date": row["results_date"],
        "timezone": row["timezone"],
        "confidence": row["confidence"],
    }


def compute_reward_score(event: dict) -> int:
    """Estimate total prize pool + participation goods/perks value in USD equivalents."""
    cash_usd = int(event.get("prize_value_usd") or 0)
    prizes_str = str(event.get("prizes") or "")
    if cash_usd == 0 and prizes_str:
        usd_match = re.search(r"\$\s*([\d,]+)", prizes_str)
        inr_match = re.search(r"(?:INR|Rs\.?)\s*([\d,]+)", prizes_str, re.IGNORECASE)
        if usd_match:
            cash_usd = int(usd_match.group(1).replace(",", ""))
        elif inr_match:
            cash_usd = int(int(inr_match.group(1).replace(",", "")) / 85)

    perks = [str(p) for p in (event.get("perks") or [])]
    perk_text = f"{prizes_str} {' '.join(perks)}".lower()
    goods_bonus = len(perks) * 400
    high_value_goods = {
        "gpu": 1200,
        "hardware": 1000,
        "cloud credit": 700,
        "api credit": 500,
        "travel": 900,
        "swag": 250,
        "hoodie": 250,
        "voucher": 300,
        "mentor": 200,
    }
    for kw, weight in high_value_goods.items():
        if kw in perk_text:
            goods_bonus += weight

    return cash_usd + goods_bonus


def resolve_overlapping_picks(
    events: list[dict], scores_map: dict[str, tuple[int, str]]
) -> dict[str, tuple[bool, str]]:
    """When two or more events overlap in schedule, pick the one with better prize/goods."""
    n = len(events)
    if n < 2:
        return {ev["id"]: (False, "") for ev in events}

    windows = [
        (parse_iso_utc(ev["kickoff"]), parse_iso_utc(ev["submission_deadline"]))
        for ev in events
    ]
    adj: list[list[int]] = [[] for _ in range(n)]
    for i in range(n):
        s_i, e_i = windows[i]
        for j in range(i + 1, n):
            s_j, e_j = windows[j]
            if s_i < e_j and s_j < e_i:
                adj[i].append(j)
                adj[j].append(i)

    visited = [False] * n
    result: dict[str, tuple[bool, str]] = {}

    for start in range(n):
        if visited[start]:
            continue
        comp: list[int] = []
        queue = deque([start])
        visited[start] = True
        while queue:
            u = queue.popleft()
            comp.append(u)
            for v in adj[u]:
                if not visited[v]:
                    visited[v] = True
                    queue.append(v)

        if len(comp) == 1:
            result[events[comp[0]]["id"]] = (False, "")
            continue

        winner_idx = max(
            comp,
            key=lambda idx: (
                compute_reward_score(events[idx]),
                scores_map.get(events[idx]["id"], (0, ""))[0],
            ),
        )
        winner = events[winner_idx]
        for idx in comp:
            ev = events[idx]
            if idx == winner_idx:
                result[ev["id"]] = (
                    True,
                    f"Best prize/goods among {len(comp)} concurrent hackathons",
                )
            else:
                result[ev["id"]] = (
                    False,
                    f"Concurrent with {winner['title']} (higher prize/goods)",
                )

    return result


def is_solo_eligible(event: dict) -> bool:
    """Return True if a solo participant (team size 1) is eligible."""
    elig = event.get("eligibility") or {}
    return int(elig.get("team_size_min") or 1) <= 1


def _passes_hard_filters(event: dict, profile: UserProfileIn, now_utc: datetime) -> bool:
    """Deterministic filter for deadline, preferred mode, and student-only eligibility."""
    if parse_iso_utc(event["reg_deadline"]) <= now_utc:
        return False

    if profile.mode_pref != "any" and event["mode"] != profile.mode_pref:
        return False

    elig = event.get("eligibility") or {}
    if elig.get("student_only") and profile.grad_year.strip().isdigit():
        if int(profile.grad_year.strip()) < now_utc.year:
            return False

    return True


def _keyword_fallback_score(event: dict, profile: UserProfileIn) -> tuple[int, str]:
    user_terms = {t.strip().lower() for t in (profile.skills + profile.interests) if t.strip()}
    ev_text = (
        f"{event['title']} {' '.join(event['themes'])} {event['description']}"
    ).lower()
    hits = [
        t
        for t in user_terms
        if re.search(rf"(?<!\w){re.escape(t)}(?!\w)", ev_text)
    ]
    score = min(95, 52 + len(hits) * 11) if hits else 48
    if hits:
        reason = f"Matches {', '.join(sorted(hits)[:3])} (keyword fallback)"
    else:
        reason = f"{event['mode'].title()} event aligned with general builder profile (fallback)"
    return score, reason


async def _score_batch_with_gemini(
    batch: list[dict], profile: UserProfileIn
) -> dict[str, tuple[int, str]]:
    profile_summary = {
        "skills": profile.skills,
        "interests": profile.interests,
        "projects": [p.model_dump() for p in profile.projects],
        "mode_pref": profile.mode_pref,
        "bio": profile.bio,
    }
    events_payload = [
        {
            "event_id": ev["id"],
            "title": ev["title"],
            "mode": ev["mode"],
            "themes": ev["themes"],
            "description": ev["description"],
            "prizes": ev["prizes"],
            "perks": ev["perks"],
            "team_size_min": int((ev.get("eligibility") or {}).get("team_size_min") or 1),
        }
        for ev in batch
    ]
    prompt = (
        "Score how well each hackathon matches the developer profile from 0 to 100.\n"
        "The applicant is targeting solo-eligible hackathons (team_size_min <= 1).\n"
        "Return one concise reason (< 14 words) referencing actual profile skills/interests/projects.\n\n"
        f"PROFILE: {json.dumps(profile_summary)}\n\n"
        f"EVENTS: {json.dumps(events_payload)}"
    )
    res = await gemini_service.generate_structured(
        model=settings.fast_model,
        prompt=prompt,
        schema_cls=BatchScoreResult,
        system_instruction="You are a concise hackathon match scorer. Output valid JSON only.",
        thinking_level="low",
    )
    return {item.event_id: (item.score, item.reason) for item in res.results}


async def recompute_matches(
    user_id: str = settings.default_user_id, db_path: str | None = None
) -> list[EventWithMatch]:
    """Filter events, score with Gemini (or fallback), resolve concurrent prize picks, and persist."""
    with get_conn(db_path) as conn:
        user_row = conn.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if not user_row:
            raise ValueError("Profile not found. Complete onboarding first.")

        profile = UserProfileIn(
            name=user_row["name"],
            email=user_row["email"],
            phone=user_row["phone"],
            college=user_row["college"],
            grad_year=user_row["grad_year"],
            skills=json.loads(user_row["skills_json"]),
            interests=json.loads(user_row["interests_json"]),
            projects=json.loads(user_row["projects_json"]),
            mode_pref=user_row["mode_pref"],
            bio=user_row["bio"],
            resume_text=user_row["resume_text"],
            links=json.loads(user_row["links_json"]),
            tone=user_row["tone"],
        )

        event_rows = conn.execute("SELECT * FROM events").fetchall()
        busy_rows = conn.execute(
            "SELECT summary, start_utc, end_utc FROM busy_blocks WHERE user_id = ?",
            (user_id,),
        ).fetchall()
        busy_blocks = [dict(r) for r in busy_rows]

    all_events = [_row_to_event_dict(r) for r in event_rows]
    now_utc = datetime.now(timezone.utc)
    eligible = [ev for ev in all_events if _passes_hard_filters(ev, profile, now_utc)]

    scores_map: dict[str, tuple[int, str]] = {}
    for i in range(0, len(eligible), 10):
        chunk = eligible[i : i + 10]
        try:
            batch_scores = await _score_batch_with_gemini(chunk, profile)
            scores_map.update(batch_scores)
        except Exception as exc:
            logger.warning("Gemini batch scoring failed, using keyword fallback: %s", exc)
            for ev in chunk:
                scores_map[ev["id"]] = _keyword_fallback_score(ev, profile)

    for ev in eligible:
        if ev["id"] not in scores_map:
            scores_map[ev["id"]] = _keyword_fallback_score(ev, profile)

    overlap_picks = resolve_overlapping_picks(eligible, scores_map)

    computed_at = utc_now_iso()
    with get_conn(db_path) as conn:
        conn.execute("DELETE FROM matches WHERE user_id = ?", (user_id,))
        for ev in eligible:
            score, reason = scores_map[ev["id"]]
            has_conflict, conflict_summary = find_conflicts(
                ev["kickoff"], ev["submission_deadline"], busy_blocks
            )
            is_best_pick, overlap_note = overlap_picks.get(ev["id"], (False, ""))
            conn.execute(
                """
                INSERT INTO matches (
                    user_id, event_id, score, reason, has_conflict, conflict_summary,
                    is_best_reward_pick, overlap_note, computed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    ev["id"],
                    int(score),
                    reason,
                    1 if has_conflict else 0,
                    conflict_summary,
                    1 if is_best_pick else 0,
                    overlap_note,
                    computed_at,
                ),
            )

    return list_events_with_matches(user_id=user_id, db_path=db_path)


def list_events_with_matches(
    user_id: str = settings.default_user_id,
    mode: str | None = None,
    hide_conflicts: bool = False,
    best_pick_only: bool = False,
    solo_only: bool = True,
    db_path: str | None = None,
) -> list[EventWithMatch]:
    """Return active events joined with Match rows, or unranked active events pre-onboarding."""
    now_utc = datetime.now(timezone.utc)
    with get_conn(db_path) as conn:
        has_matches = (
            conn.execute(
                "SELECT 1 FROM matches WHERE user_id = ? LIMIT 1", (user_id,)
            ).fetchone()
            is not None
        )
        rows = conn.execute(
            """
            SELECT e.*, m.score AS m_score, m.reason AS m_reason,
                   m.has_conflict AS m_has_conflict, m.conflict_summary AS m_conflict_summary,
                   m.is_best_reward_pick AS m_is_best_reward_pick,
                   m.overlap_note AS m_overlap_note,
                   m.computed_at AS m_computed_at
            FROM events e
            LEFT JOIN matches m ON m.event_id = e.id AND m.user_id = ?
            """,
            (user_id,),
        ).fetchall()

    items: list[EventWithMatch] = []
    for r in rows:
        ev = _row_to_event_dict(r)
        if parse_iso_utc(ev["reg_deadline"]) <= now_utc:
            continue
        if has_matches and r["m_score"] is None:
            continue
        if mode and mode != "any" and ev["mode"] != mode:
            continue
        if solo_only and not is_solo_eligible(ev):
            continue

        match_obj = None
        if r["m_score"] is not None:
            has_conf = bool(r["m_has_conflict"])
            overlap_note = r["m_overlap_note"] or ""
            is_best_pick = bool(r["m_is_best_reward_pick"])
            if hide_conflicts and has_conf:
                continue
            if best_pick_only and overlap_note.startswith("Concurrent with"):
                continue
            match_obj = MatchOut(
                score=int(r["m_score"]),
                reason=r["m_reason"],
                has_conflict=has_conf,
                conflict_summary=r["m_conflict_summary"] or "",
                is_best_reward_pick=is_best_pick,
                overlap_note=overlap_note,
                computed_at=r["m_computed_at"],
            )

        items.append(EventWithMatch(**ev, match=match_obj))

    if has_matches:
        items.sort(
            key=lambda x: (
                0 if (x.match and x.match.overlap_note.startswith("Concurrent with")) else 1,
                x.match.score if x.match else -1,
                compute_reward_score(x.model_dump()),
            ),
            reverse=True,
        )
    else:
        items.sort(key=lambda x: x.reg_deadline)
    return items
