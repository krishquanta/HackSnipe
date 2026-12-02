import json
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.db import get_conn, utc_now_iso
from app.models import AuthUserOut, ResumeExtractedProfile, UserProfileIn, UserProfileOut
from app.services.auth import get_current_user
from app.services.gemini_client import GeminiNotConfiguredError
from app.services.resume_parser import parse_resume_pdf

router = APIRouter(prefix="/api/profile", tags=["profile"])


def _row_to_profile(row, busy_count: int) -> UserProfileOut:
    return UserProfileOut(
        id=row["id"],
        name=row["name"],
        email=row["email"],
        phone=row["phone"],
        college=row["college"],
        grad_year=row["grad_year"],
        skills=json.loads(row["skills_json"]),
        interests=json.loads(row["interests_json"]),
        projects=json.loads(row["projects_json"]),
        mode_pref=row["mode_pref"],
        bio=row["bio"],
        resume_text=row["resume_text"],
        links=json.loads(row["links_json"]),
        tone=row["tone"],
        updated_at=row["updated_at"],
        busy_blocks_count=busy_count,
    )


@router.get("", response_model=UserProfileOut)
async def get_profile(
    current_user: AuthUserOut = Depends(get_current_user),
) -> UserProfileOut:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE id = ?", (current_user.id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Profile not created yet")
        busy_count = conn.execute(
            "SELECT COUNT(*) AS c FROM busy_blocks WHERE user_id = ?",
            (current_user.id,),
        ).fetchone()["c"]
        return _row_to_profile(row, busy_count)


@router.put("", response_model=UserProfileOut)
async def upsert_profile(
    payload: UserProfileIn,
    current_user: AuthUserOut = Depends(get_current_user),
) -> UserProfileOut:
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO users (
                id, name, email, phone, college, grad_year,
                skills_json, interests_json, projects_json,
                mode_pref, bio, resume_text, links_json, tone, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name,
                email=excluded.email,
                phone=excluded.phone,
                college=excluded.college,
                grad_year=excluded.grad_year,
                skills_json=excluded.skills_json,
                interests_json=excluded.interests_json,
                projects_json=excluded.projects_json,
                mode_pref=excluded.mode_pref,
                bio=excluded.bio,
                resume_text=excluded.resume_text,
                links_json=excluded.links_json,
                tone=excluded.tone,
                updated_at=excluded.updated_at
            """,
            (
                current_user.id,
                payload.name.strip(),
                payload.email.strip(),
                payload.phone.strip(),
                payload.college.strip(),
                payload.grad_year.strip(),
                json.dumps([s.strip() for s in payload.skills if s.strip()]),
                json.dumps([i.strip() for i in payload.interests if i.strip()]),
                json.dumps([p.model_dump() for p in payload.projects]),
                payload.mode_pref,
                payload.bio.strip(),
                payload.resume_text.strip(),
                json.dumps(payload.links.model_dump()),
                payload.tone,
                now,
            ),
        )
        row = conn.execute(
            "SELECT * FROM users WHERE id = ?", (current_user.id,)
        ).fetchone()
        busy_count = conn.execute(
            "SELECT COUNT(*) AS c FROM busy_blocks WHERE user_id = ?",
            (current_user.id,),
        ).fetchone()["c"]
        return _row_to_profile(row, busy_count)


class ResumeParseResponse(ResumeExtractedProfile):
    resume_text: str


@router.post("/resume", response_model=ResumeParseResponse)
async def upload_resume(
    file: UploadFile = File(...),
    current_user: AuthUserOut = Depends(get_current_user),
) -> ResumeParseResponse:
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
    data = await file.read()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="PDF must be <= 5 MB.")

    try:
        raw_text, extracted = await parse_resume_pdf(data)
    except GeminiNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail=f"Resume extraction failed: {exc}"
        ) from exc

    return ResumeParseResponse(**extracted.model_dump(), resume_text=raw_text)
