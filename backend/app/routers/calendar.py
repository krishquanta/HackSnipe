import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response

from app.db import get_conn
from app.models import AuthUserOut, BusyBlockOut
from app.services.auth import get_current_user
from app.services.calendar_ics import build_event_ics, parse_ics_bytes, parse_iso_utc

router = APIRouter(tags=["calendar"])


def _ensure_user_exists(conn, user_id: str) -> None:
    row = conn.execute(
        "SELECT id FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    if not row:
        raise HTTPException(
            status_code=400,
            detail="Save your profile first before importing calendar busy blocks.",
        )


@router.get("/api/calendar/busy", response_model=list[BusyBlockOut])
async def list_busy_blocks(
    current_user: AuthUserOut = Depends(get_current_user),
) -> list[BusyBlockOut]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, summary, start_utc, end_utc, source FROM busy_blocks WHERE user_id = ? ORDER BY start_utc",
            (current_user.id,),
        ).fetchall()
    return [BusyBlockOut(**dict(r)) for r in rows]


@router.post("/api/calendar/import", response_model=list[BusyBlockOut])
async def import_ics_calendar(
    file: UploadFile = File(...),
    current_user: AuthUserOut = Depends(get_current_user),
) -> list[BusyBlockOut]:
    if not (file.filename or "").lower().endswith(".ics"):
        raise HTTPException(status_code=400, detail="Please upload a valid .ics file.")
    raw = await file.read()
    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail=".ics file must be <= 5 MB.")
    try:
        parsed = parse_ics_bytes(raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid .ics file: {exc}") from exc

    with get_conn() as conn:
        _ensure_user_exists(conn, current_user.id)
        conn.execute(
            "DELETE FROM busy_blocks WHERE user_id = ? AND source = 'ics_upload'",
            (current_user.id,),
        )
        for blk in parsed:
            conn.execute(
                "INSERT INTO busy_blocks (id, user_id, summary, start_utc, end_utc, source) VALUES (?, ?, ?, ?, ?, 'ics_upload')",
                (
                    uuid.uuid4().hex[:12],
                    current_user.id,
                    blk["summary"],
                    blk["start_utc"],
                    blk["end_utc"],
                ),
            )
        rows = conn.execute(
            "SELECT id, summary, start_utc, end_utc, source FROM busy_blocks WHERE user_id = ? ORDER BY start_utc",
            (current_user.id,),
        ).fetchall()
    return [BusyBlockOut(**dict(r)) for r in rows]


@router.post("/api/calendar/demo-busy", response_model=list[BusyBlockOut])
async def seed_demo_busy_blocks(
    current_user: AuthUserOut = Depends(get_current_user),
) -> list[BusyBlockOut]:
    """Seed realistic busy blocks overlapping event #2 kickoff for instant conflict testing."""
    with get_conn() as conn:
        _ensure_user_exists(conn, current_user.id)
        target = conn.execute(
            "SELECT kickoff FROM events WHERE id = 'evt-real-form-demo'"
        ).fetchone()
        anchor = (
            parse_iso_utc(target["kickoff"])
            if target
            else datetime.now(timezone.utc) + timedelta(days=10)
        )
        demo_blocks = [
            (
                "Midterm Exam: Distributed Systems",
                anchor + timedelta(hours=2),
                anchor + timedelta(hours=5),
            ),
            (
                "Campus Robotics Club Demo Day",
                anchor + timedelta(days=4),
                anchor + timedelta(days=4, hours=4),
            ),
        ]
        conn.execute(
            "DELETE FROM busy_blocks WHERE user_id = ? AND source = 'demo_seed'",
            (current_user.id,),
        )
        for summary, start_dt, end_dt in demo_blocks:
            conn.execute(
                "INSERT INTO busy_blocks (id, user_id, summary, start_utc, end_utc, source) VALUES (?, ?, ?, ?, ?, 'demo_seed')",
                (
                    uuid.uuid4().hex[:12],
                    current_user.id,
                    summary,
                    start_dt.replace(microsecond=0).isoformat(),
                    end_dt.replace(microsecond=0).isoformat(),
                ),
            )
        rows = conn.execute(
            "SELECT id, summary, start_utc, end_utc, source FROM busy_blocks WHERE user_id = ? ORDER BY start_utc",
            (current_user.id,),
        ).fetchall()
    return [BusyBlockOut(**dict(r)) for r in rows]


@router.get("/api/events/{event_id}/ics")
async def download_event_ics(event_id: str) -> Response:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Event not found")
        event_dict = {
            "id": row["id"],
            "title": row["title"],
            "organizer": row["organizer"],
            "url": row["url"],
            "registration_url": row["registration_url"],
            "mode": row["mode"],
            "location": row["location"],
            "themes": json.loads(row["themes_json"]),
            "prizes": row["prizes"],
            "reg_deadline": row["reg_deadline"],
            "kickoff": row["kickoff"],
            "submission_deadline": row["submission_deadline"],
        }
    ics_bytes = build_event_ics(event_dict)
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", event_id) or "event"
    return Response(
        content=ics_bytes,
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="hacksnipe-{safe_id}.ics"'
        },
    )
