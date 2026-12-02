import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

from app.config import settings

SEED_FILE = Path(__file__).resolve().parent / "seed" / "seed_events.json"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS auth_accounts (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS auth_sessions (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES auth_accounts(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY DEFAULT 'default',
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT DEFAULT '',
    college TEXT DEFAULT '',
    grad_year TEXT DEFAULT '',
    skills_json TEXT NOT NULL DEFAULT '[]',
    interests_json TEXT NOT NULL DEFAULT '[]',
    projects_json TEXT NOT NULL DEFAULT '[]',
    mode_pref TEXT NOT NULL DEFAULT 'any',
    bio TEXT DEFAULT '',
    resume_text TEXT DEFAULT '',
    links_json TEXT NOT NULL DEFAULT '{}',
    tone TEXT NOT NULL DEFAULT 'concise',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    organizer TEXT NOT NULL,
    url TEXT NOT NULL,
    registration_url TEXT NOT NULL,
    is_mock INTEGER NOT NULL DEFAULT 0,
    source TEXT NOT NULL DEFAULT 'seed',
    mode TEXT NOT NULL,
    location TEXT DEFAULT 'Online',
    themes_json TEXT NOT NULL DEFAULT '[]',
    prizes TEXT DEFAULT '',
    prize_value_usd INTEGER NOT NULL DEFAULT 0,
    perks_json TEXT NOT NULL DEFAULT '[]',
    eligibility_json TEXT NOT NULL DEFAULT '{}',
    description TEXT NOT NULL DEFAULT '',
    reg_deadline TEXT NOT NULL,
    kickoff TEXT NOT NULL,
    submission_deadline TEXT NOT NULL,
    results_date TEXT,
    timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',
    confidence TEXT NOT NULL DEFAULT 'high'
);

CREATE TABLE IF NOT EXISTS busy_blocks (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    summary TEXT NOT NULL,
    start_utc TEXT NOT NULL,
    end_utc TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'ics_upload',
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS matches (
    user_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    score INTEGER NOT NULL,
    reason TEXT NOT NULL,
    has_conflict INTEGER NOT NULL DEFAULT 0,
    conflict_summary TEXT DEFAULT '',
    is_best_reward_pick INTEGER NOT NULL DEFAULT 0,
    overlap_note TEXT DEFAULT '',
    computed_at TEXT NOT NULL,
    PRIMARY KEY (user_id, event_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS applications (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    status TEXT NOT NULL,
    stop_reason TEXT DEFAULT '',
    form_fields_json TEXT NOT NULL DEFAULT '[]',
    drafted_answers_json TEXT NOT NULL DEFAULT '{}',
    final_answers_json TEXT NOT NULL DEFAULT '{}',
    log_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
);
"""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@contextmanager
def get_conn(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    """Open a SQLite connection configured with Row factory and foreign keys."""
    target = db_path or settings.db_path
    conn = sqlite3.connect(target, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _resolve_offset_iso(base_midnight: datetime, days: int, hour: int = 12) -> str:
    dt = base_midnight + timedelta(days=days, hours=hour)
    return dt.replace(microsecond=0).isoformat()


def seed_events_if_needed(conn: sqlite3.Connection) -> None:
    """Idempotently load relative-offset events from seed_events.json."""
    if not SEED_FILE.exists():
        return
    raw_events = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    base_midnight = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    for item in raw_events:
        reg_url = item["registration_url"]
        if item.get("use_real_form_url"):
            reg_url = settings.real_form_url
        elif item.get("is_mock"):
            reg_url = f"{settings.mock_form_base_url}?event_id={item['id']}"

        existing = conn.execute(
            "SELECT id, registration_url FROM events WHERE id = ?", (item["id"],)
        ).fetchone()
        if existing:
            updates = []
            params = []
            if (item.get("use_real_form_url") or item.get("is_mock")) and existing["registration_url"] != reg_url:
                updates.append("registration_url = ?")
                params.append(reg_url)
            updates.extend(["prize_value_usd = ?", "perks_json = ?"])
            params.extend([int(item.get("prize_value_usd", 0)), json.dumps(item.get("perks", []))])
            params.append(item["id"])
            conn.execute(
                f"UPDATE events SET {', '.join(updates)} WHERE id = ?",
                tuple(params),
            )
            continue

        reg_deadline = _resolve_offset_iso(base_midnight, item["reg_offset_days"], 18)
        kickoff = _resolve_offset_iso(base_midnight, item["kickoff_offset_days"], 4)
        submission_deadline = _resolve_offset_iso(
            base_midnight, item["submission_offset_days"], 16
        )
        results_date = (
            _resolve_offset_iso(base_midnight, item["results_offset_days"], 12)
            if item.get("results_offset_days") is not None
            else None
        )

        conn.execute(
            """
            INSERT INTO events (
                id, title, organizer, url, registration_url, is_mock, source,
                mode, location, themes_json, prizes, prize_value_usd, perks_json,
                eligibility_json, description,
                reg_deadline, kickoff, submission_deadline, results_date, timezone, confidence
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item["id"],
                item["title"],
                item["organizer"],
                item["url"],
                reg_url,
                1 if item.get("is_mock") else 0,
                item.get("source", "seed"),
                item["mode"],
                item.get("location", "Online"),
                json.dumps(item.get("themes", [])),
                item.get("prizes", ""),
                int(item.get("prize_value_usd", 0)),
                json.dumps(item.get("perks", [])),
                json.dumps(item.get("eligibility", {})),
                item.get("description", ""),
                reg_deadline,
                kickoff,
                submission_deadline,
                results_date,
                item.get("timezone", "Asia/Kolkata"),
                item.get("confidence", "high"),
            ),
        )


def recover_stale_applications(conn: sqlite3.Connection) -> None:
    """Mark any active browser-dependent applications as failed on server startup."""
    now = utc_now_iso()
    conn.execute(
        """
        UPDATE applications
        SET status = 'failed',
            stop_reason = 'Server restarted while browser session was active',
            updated_at = ?
        WHERE status IN ('drafting', 'awaiting_approval', 'needs_human', 'approved')
        """,
        (now,),
    )


def _ensure_migrations(conn: sqlite3.Connection) -> None:
    """Idempotently add new columns to existing SQLite tables."""
    ev_cols = {r["name"] for r in conn.execute("PRAGMA table_info(events)").fetchall()}
    if "prize_value_usd" not in ev_cols:
        conn.execute("ALTER TABLE events ADD COLUMN prize_value_usd INTEGER NOT NULL DEFAULT 0")
    if "perks_json" not in ev_cols:
        conn.execute("ALTER TABLE events ADD COLUMN perks_json TEXT NOT NULL DEFAULT '[]'")

    match_cols = {r["name"] for r in conn.execute("PRAGMA table_info(matches)").fetchall()}
    if "is_best_reward_pick" not in match_cols:
        conn.execute("ALTER TABLE matches ADD COLUMN is_best_reward_pick INTEGER NOT NULL DEFAULT 0")
    if "overlap_note" not in match_cols:
        conn.execute("ALTER TABLE matches ADD COLUMN overlap_note TEXT DEFAULT ''")


def init_db(db_path: str | None = None) -> None:
    """Initialize database schema, recover stale sessions, and seed events."""
    with get_conn(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        _ensure_migrations(conn)
        seed_events_if_needed(conn)
        recover_stale_applications(conn)
