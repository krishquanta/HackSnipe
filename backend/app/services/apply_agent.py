import asyncio
import json
import uuid
from dataclasses import dataclass, field
from typing import Any

from fastapi import HTTPException
from playwright.async_api import Browser, BrowserContext, Page, Playwright, async_playwright

from app.config import settings
from app.db import get_conn, utc_now_iso
from app.models import ApplicationOut, ApplicationStatus, FormField, LogEntry, UserProfileIn
from app.services.form_mapper import classify_and_map_fields


EXTRACT_FIELDS_JS = """
() => {
  const results = [];
  let idx = 0;

  const isVisible = (el) => {
    const style = window.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden' || el.disabled) return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  };

  const findLabel = (el) => {
    if (el.getAttribute('aria-label')) return el.getAttribute('aria-label').trim();
    const labelledBy = el.getAttribute('aria-labelledby');
    if (labelledBy) {
      const text = labelledBy.split(/\\s+/).map(id => document.getElementById(id)?.innerText || '').join(' ').trim();
      if (text) return text;
    }
    if (el.id) {
      const explicit = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (explicit) return explicit.innerText.trim();
    }
    const parentLabel = el.closest('label');
    if (parentLabel) return parentLabel.innerText.trim();
    const semanticContainer = el.closest('[role="listitem"], .form-group, fieldset');
    if (semanticContainer) {
      const heading = semanticContainer.querySelector('[role="heading"], legend, label');
      if (heading) return heading.innerText.trim();
    }
    let ancestor = el.parentElement;
    while (ancestor && ancestor !== document.body) {
      const heading = ancestor.querySelector(':scope > [role="heading"], :scope > legend, :scope > label');
      if (heading) return heading.innerText.trim();
      ancestor = ancestor.parentElement;
    }
    return (el.getAttribute('placeholder') || el.getAttribute('name') || '').trim();
  };

  const extractWordLimit = (label) => {
    const m = label.match(/(?:max|limit|within|under)\\s*(\\d+)\\s*words?/i);
    return m ? parseInt(m[1], 10) : null;
  };

  const radioGroups = new Map();
  const nativeControls = document.querySelectorAll('input, textarea, select');
  for (const el of nativeControls) {
    const tag = el.tagName.toLowerCase();
    const typeAttr = (el.getAttribute('type') || 'text').toLowerCase();
    if (['hidden', 'submit', 'button', 'reset', 'file'].includes(typeAttr)) continue;
    if (el.id === 'captcha-human-check') continue;
    if (!isVisible(el)) continue;

    if (typeAttr === 'radio') {
      const groupName = el.getAttribute('name') || el.id || `radio_${radioGroups.size + 1}`;
      const optLabelEl = el.id ? document.querySelector(`label[for="${CSS.escape(el.id)}"]`) : el.closest('label');
      const optText = (optLabelEl?.innerText || el.value || '').trim();
      const groupContainer = el.closest('[role="listitem"], .form-group, fieldset') || el.parentElement;
      const groupHeading = groupContainer?.querySelector('[role="heading"], legend, label')?.innerText?.trim() || groupName;
      el.setAttribute('data-hacksnipe-id', groupName);
      if (optText) el.setAttribute('data-hacksnipe-option', optText);
      if (!radioGroups.has(groupName)) {
        radioGroups.set(groupName, {
          field_id: groupName,
          label: groupHeading,
          field_type: 'radio',
          required: el.hasAttribute('required') || el.getAttribute('aria-required') === 'true' || groupHeading.includes('*'),
          options: [],
          max_words: null,
        });
      }
      if (optText) radioGroups.get(groupName).options.push(optText);
      continue;
    }

    const label = findLabel(el);
    if (!label) continue;

    idx += 1;
    const fieldId = el.getAttribute('name') || el.id || `field_${idx}`;
    el.setAttribute('data-hacksnipe-id', fieldId);

    let fieldType = 'text';
    if (tag === 'textarea') fieldType = 'textarea';
    else if (tag === 'select') fieldType = 'select';
    else if (typeAttr === 'email') fieldType = 'email';
    else if (typeAttr === 'tel') fieldType = 'tel';
    else if (typeAttr === 'url') fieldType = 'url';
    else if (typeAttr === 'checkbox') fieldType = 'checkbox';

    const options = tag === 'select'
      ? Array.from(el.options).map(o => o.text || o.value).filter(v => v.trim() !== '' && !/^select\\b/i.test(v.trim()))
      : [];

    results.push({
      field_id: fieldId,
      label,
      field_type: fieldType,
      required: el.hasAttribute('required') || el.getAttribute('aria-required') === 'true' || label.includes('*'),
      options,
      max_words: extractWordLimit(label),
    });
  }

  for (const group of radioGroups.values()) {
    results.push(group);
  }

  // Fallback for custom ARIA widgets (e.g. Google Forms role="listbox" / contenteditable)
  const ariaControls = document.querySelectorAll('[role="textbox"], [role="listbox"], [contenteditable="true"]');
  for (const el of ariaControls) {
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName)) continue;
    if (!isVisible(el)) continue;
    const label = findLabel(el);
    if (!label) continue;

    idx += 1;
    const fieldId = `aria_${idx}`;
    el.setAttribute('data-hacksnipe-id', fieldId);
    const role = el.getAttribute('role');
    const options = role === 'listbox'
      ? Array.from(el.querySelectorAll('[role="option"]')).map(o => o.innerText.trim()).filter(Boolean)
      : [];

    results.push({
      field_id: fieldId,
      label,
      field_type: role === 'listbox' ? 'select' : 'textarea',
      required: el.getAttribute('aria-required') === 'true' || label.includes('*'),
      options,
      max_words: extractWordLimit(label),
    });
  }

  return results;
}
"""


@dataclass
class ActiveAgentSession:
    application_id: str
    event_id: str
    is_mock: bool
    playwright: Playwright | None = None
    browser: Browser | None = None
    context: BrowserContext | None = None
    page: Page | None = None
    gate_event: asyncio.Event = field(default_factory=asyncio.Event)
    cancel_event: asyncio.Event = field(default_factory=asyncio.Event)
    approved_answers: dict[str, str] = field(default_factory=dict)
    consent_confirmed: bool = False
    task: asyncio.Task | None = None
    sse_queues: list[asyncio.Queue] = field(default_factory=list)


class AgentSessionManager:
    """Manages live headed Playwright sessions, SSE log streaming, and approval gates."""

    def __init__(self) -> None:
        self.sessions: dict[str, ActiveAgentSession] = {}

    def _load_user_and_event(self, event_id: str, user_id: str) -> tuple[UserProfileIn, dict]:
        with get_conn() as conn:
            u = conn.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            if not u:
                raise HTTPException(
                    status_code=400, detail="Complete your profile before applying."
                )
            ev = conn.execute(
                "SELECT * FROM events WHERE id = ?", (event_id,)
            ).fetchone()
            if not ev:
                raise HTTPException(status_code=404, detail="Event not found.")

        profile = UserProfileIn(
            name=u["name"],
            email=u["email"],
            phone=u["phone"],
            college=u["college"],
            grad_year=u["grad_year"],
            skills=json.loads(u["skills_json"]),
            interests=json.loads(u["interests_json"]),
            projects=json.loads(u["projects_json"]),
            mode_pref=u["mode_pref"],
            bio=u["bio"],
            resume_text=u["resume_text"],
            links=json.loads(u["links_json"]),
            tone=u["tone"],
        )
        event = {
            "id": ev["id"],
            "title": ev["title"],
            "registration_url": ev["registration_url"],
            "is_mock": bool(ev["is_mock"]),
            "themes": json.loads(ev["themes_json"]),
            "eligibility": json.loads(ev["eligibility_json"] or "{}"),
            "description": ev["description"],
        }
        return profile, event

    def get_application(self, app_id: str, user_id: str | None = None) -> ApplicationOut:
        with get_conn() as conn:
            if user_id is not None:
                row = conn.execute(
                    """
                    SELECT a.*, e.title AS event_title, e.is_mock AS event_is_mock
                    FROM applications a
                    JOIN events e ON e.id = a.event_id
                    WHERE a.id = ? AND a.user_id = ?
                    """,
                    (app_id, user_id),
                ).fetchone()
            else:
                row = conn.execute(
                    """
                    SELECT a.*, e.title AS event_title, e.is_mock AS event_is_mock
                    FROM applications a
                    JOIN events e ON e.id = a.event_id
                    WHERE a.id = ?
                    """,
                    (app_id,),
                ).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Application not found.")
        session = self.sessions.get(row["id"])
        effective_is_mock = (
            session.is_mock
            if session is not None
            else (bool(row["event_is_mock"]) or not settings.online_mode)
        )
        return ApplicationOut(
            id=row["id"],
            event_id=row["event_id"],
            event_title=row["event_title"],
            is_mock=effective_is_mock,
            status=row["status"],
            stop_reason=row["stop_reason"] or "",
            form_fields=[FormField(**f) for f in json.loads(row["form_fields_json"])],
            drafted_answers=json.loads(row["drafted_answers_json"]),
            final_answers=json.loads(row["final_answers_json"]),
            log=[LogEntry(**entry) for entry in json.loads(row["log_json"])],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def list_applications(self, user_id: str) -> list[ApplicationOut]:
        with get_conn() as conn:
            rows = conn.execute(
                """
                SELECT a.*, e.title AS event_title, e.is_mock AS event_is_mock
                FROM applications a
                JOIN events e ON e.id = a.event_id
                WHERE a.user_id = ?
                ORDER BY a.created_at DESC
                """,
                (user_id,),
            ).fetchall()
        return [
            ApplicationOut(
                id=r["id"],
                event_id=r["event_id"],
                event_title=r["event_title"],
                is_mock=(
                    self.sessions[r["id"]].is_mock
                    if r["id"] in self.sessions
                    else (bool(r["event_is_mock"]) or not settings.online_mode)
                ),
                status=r["status"],
                stop_reason=r["stop_reason"] or "",
                form_fields=[FormField(**f) for f in json.loads(r["form_fields_json"])],
                drafted_answers=json.loads(r["drafted_answers_json"]),
                final_answers=json.loads(r["final_answers_json"]),
                log=[LogEntry(**entry) for entry in json.loads(r["log_json"])],
                created_at=r["created_at"],
                updated_at=r["updated_at"],
            )
            for r in rows
        ]

    async def _push_sse(self, app_id: str, event_name: str, data: dict[str, Any]) -> None:
        session = self.sessions.get(app_id)
        if not session:
            return
        payload = {"event": event_name, "data": data}
        for q in list(session.sse_queues):
            await q.put(payload)

    async def _append_log(
        self, app_id: str, step: str, message: str, level: str = "info"
    ) -> None:
        now = utc_now_iso()
        with get_conn() as conn:
            row = conn.execute(
                "SELECT log_json FROM applications WHERE id = ?", (app_id,)
            ).fetchone()
            if not row:
                return
            logs = json.loads(row["log_json"])
            entry = {
                "seq": len(logs) + 1,
                "ts": now,
                "level": level,
                "step": step,
                "message": message,
            }
            logs.append(entry)
            conn.execute(
                "UPDATE applications SET log_json = ?, updated_at = ? WHERE id = ?",
                (json.dumps(logs), now, app_id),
            )
        await self._push_sse(app_id, "log", entry)

    async def _update_state(
        self,
        app_id: str,
        status: ApplicationStatus,
        stop_reason: str = "",
        form_fields: list[FormField] | None = None,
        drafted_answers: dict[str, str] | None = None,
        final_answers: dict[str, str] | None = None,
    ) -> None:
        now = utc_now_iso()
        with get_conn() as conn:
            sets = ["status = ?", "stop_reason = ?", "updated_at = ?"]
            vals: list[Any] = [status, stop_reason, now]
            if form_fields is not None:
                sets.append("form_fields_json = ?")
                vals.append(json.dumps([f.model_dump() for f in form_fields]))
            if drafted_answers is not None:
                sets.append("drafted_answers_json = ?")
                vals.append(json.dumps(drafted_answers))
            if final_answers is not None:
                sets.append("final_answers_json = ?")
                vals.append(json.dumps(final_answers))
            vals.append(app_id)
            conn.execute(
                f"UPDATE applications SET {', '.join(sets)} WHERE id = ?", tuple(vals)
            )
        app_out = self.get_application(app_id)
        await self._push_sse(app_id, "state", app_out.model_dump())

    async def _close_browser(self, session: ActiveAgentSession) -> None:
        try:
            if session.browser:
                await session.browser.close()
        except Exception:
            pass
        try:
            if session.playwright:
                await session.playwright.stop()
        except Exception:
            pass
        session.browser = None
        session.context = None
        session.page = None
        session.playwright = None

    async def start_application(
        self,
        event_id: str,
        user_id: str,
        force: bool = False,
        simulate_captcha: bool = False,
    ) -> ApplicationOut:
        # Enforce 1 active browser session at a time
        for existing_id, existing in list(self.sessions.items()):
            app = self.get_application(existing_id)
            if app.status == "drafting" and not force:
                raise HTTPException(
                    status_code=409,
                    detail="An agent is already drafting another application. Cancel it or pass force=true.",
                )
            await self.cancel_application(existing_id, reason="Replaced by new application")

        profile, event = self._load_user_and_event(event_id, user_id)
        app_id = f"app-{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        with get_conn() as conn:
            conn.execute(
                """
                INSERT INTO applications (
                    id, user_id, event_id, status, stop_reason,
                    form_fields_json, drafted_answers_json, final_answers_json, log_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, 'drafting', '', '[]', '{}', '{}', '[]', ?, ?)
                """,
                (app_id, user_id, event_id, now, now),
            )

        use_local_form = bool(event["is_mock"]) or (not settings.online_mode)
        session = ActiveAgentSession(
            application_id=app_id,
            event_id=event_id,
            is_mock=use_local_form,
        )
        self.sessions[app_id] = session
        session.task = asyncio.create_task(
            self._run_session(session, profile, event, simulate_captcha)
        )
        return self.get_application(app_id)

    async def _detect_stop_conditions(self, page: Page) -> str:
        """Return a human-readable stop reason if a blocking wall is present, else ''."""
        captcha_checks = [
            'iframe[src*="recaptcha"]',
            'iframe[src*="hcaptcha"]',
            'iframe[src*="turnstile"]',
            '[data-hacksnipe-captcha="active"]',
        ]
        for sel in captcha_checks:
            if await page.locator(sel).count() > 0:
                return "CAPTCHA challenge detected. Complete it in the browser window, then click Re-scan Form."

        body_text = (await page.locator("body").inner_text()).lower()
        if "verify you are human" in body_text and await page.locator('[data-hacksnipe-captcha="solved"]').count() == 0:
            return "Human verification prompt detected. Complete it in the browser, then click Re-scan Form."

        if await page.locator('input[type="password"]').count() > 0:
            return "Login wall detected (password field). Sign in inside the browser window, then click Re-scan Form."

        if (
            await page.locator('iframe[src*="stripe"], input[name*="cardnumber"], input[autocomplete="cc-number"]').count()
            > 0
        ):
            return "Payment input detected. HackSnipe never enters payment details."

        return ""

    async def _fill_single_field(self, page: Page, field: FormField, value: str) -> None:
        if not value or value == "NEEDS_USER_INPUT" or field.mapping_kind == "skip_consent":
            return

        locator = None
        by_label = page.get_by_label(field.label, exact=True)
        if await by_label.count() == 1:
            locator = by_label.first
        else:
            fallback = page.locator(f'[data-hacksnipe-id="{field.field_id}"]')
            if await fallback.count() >= 1:
                locator = fallback.first

        if locator is None:
            return

        if field.field_type == "select":
            tag = await locator.evaluate("el => el.tagName.toLowerCase()")
            if tag == "select":
                try:
                    await locator.select_option(label=value)
                except Exception:
                    await locator.select_option(value=value)
            else:
                await locator.click()
                opt = page.get_by_role("option", name=value).first
                await opt.click()
        elif field.field_type == "radio":
            opt_loc = page.locator(
                f'[data-hacksnipe-id="{field.field_id}"][data-hacksnipe-option="{value}"]'
            )
            if await opt_loc.count() >= 1:
                await opt_loc.first.check()
            else:
                await locator.check()
        elif field.field_type == "checkbox":
            await locator.check()
        else:
            await locator.fill(value)

    async def _run_session(
        self,
        session: ActiveAgentSession,
        profile: UserProfileIn,
        event: dict,
        simulate_captcha: bool,
    ) -> None:
        app_id = session.application_id
        keep_open_for_manual = False
        try:
            team_min = int((event.get("eligibility") or {}).get("team_size_min") or 1)
            if team_min > 1:
                await self._append_log(
                    app_id,
                    "team_notice",
                    f"Team hackathon (min {team_min} members) — requires {team_min - 1}+ additional team member(s).",
                    level="warn",
                )
            await self._append_log(app_id, "launch", "Launching headed Chromium browser...")
            session.playwright = await async_playwright().start()
            session.browser = await session.playwright.chromium.launch(
                headless=settings.headless
            )
            session.context = await session.browser.new_context(
                viewport={"width": 1100, "height": 820}
            )
            session.page = await session.context.new_page()

            use_local_form = session.is_mock
            if use_local_form:
                target_url = f"{settings.mock_form_base_url}?event_id={event['id']}"
                if simulate_captcha:
                    target_url = f"{target_url}&simulate_captcha=1"
                if not event["is_mock"]:
                    await self._append_log(
                        app_id,
                        "offline_route",
                        f"Offline mode active — routing '{event['title']}' to local registration portal.",
                    )
            else:
                target_url = event["registration_url"]

            await self._append_log(app_id, "navigate", f"Navigating to {target_url}")
            await session.page.goto(target_url, wait_until="domcontentloaded", timeout=25000)

            while True:
                if session.cancel_event.is_set():
                    return
                stop_reason = await self._detect_stop_conditions(session.page)
                if not stop_reason:
                    break
                await self._append_log(app_id, "stop_condition", stop_reason, level="warn")
                await self._update_state(app_id, "needs_human", stop_reason=stop_reason)
                session.gate_event.clear()
                await asyncio.wait_for(
                    session.gate_event.wait(), timeout=settings.session_timeout_seconds
                )
                if session.cancel_event.is_set():
                    return
                await self._append_log(app_id, "resume", "Re-scanning open browser tab...")
                await self._update_state(app_id, "drafting", stop_reason="")

            raw_fields = await session.page.evaluate(EXTRACT_FIELDS_JS)
            fields = [FormField(**f) for f in raw_fields]
            await self._append_log(
                app_id, "extract", f"Extracted {len(fields)} form fields from DOM"
            )

            fields, drafted = await classify_and_map_fields(fields, profile, event)
            det_count = sum(1 for f in fields if f.mapping_kind == "deterministic")
            llm_count = sum(1 for f in fields if f.mapping_kind == "llm")
            await self._append_log(
                app_id,
                "draft",
                f"Mapped {det_count} deterministic fields; drafted {llm_count} custom fields via Gemini",
            )

            for f in fields:
                if session.cancel_event.is_set():
                    return
                if f.mapping_kind == "skip_consent":
                    await self._append_log(
                        app_id,
                        "consent_skip",
                        f"Left consent checkbox unticked: {f.label}",
                        level="warn",
                    )
                    continue
                val = drafted.get(f.field_id, "")
                if val == "NEEDS_USER_INPUT":
                    await self._append_log(
                        app_id,
                        "needs_input",
                        f"Needs user input for '{f.label}' (not in profile)",
                        level="warn",
                    )
                    continue
                await self._fill_single_field(session.page, f, val)
                await self._append_log(app_id, "fill", f"Filled '{f.label}'")
                await asyncio.sleep(0.8)

            await self._append_log(
                app_id,
                "pause",
                "Paused before Submit — review drafts in dashboard and click Approve.",
            )
            session.gate_event.clear()
            await self._update_state(
                app_id,
                "awaiting_approval",
                form_fields=fields,
                drafted_answers=drafted,
            )

            await asyncio.wait_for(
                session.gate_event.wait(), timeout=settings.session_timeout_seconds
            )
            if session.cancel_event.is_set():
                return

            final_answers = session.approved_answers or drafted
            for f in fields:
                if f.mapping_kind == "skip_consent":
                    continue
                if f.field_id in final_answers:
                    await self._fill_single_field(
                        session.page, f, final_answers[f.field_id]
                    )

            if session.is_mock:
                if session.consent_confirmed:
                    consent_box = session.page.locator('input[name="consent_terms"]')
                    if await consent_box.count() > 0:
                        await consent_box.first.check()
                        await self._append_log(
                            app_id,
                            "consent_checked",
                            "Checked consent box per explicit user confirmation",
                        )
                await self._append_log(app_id, "submit", "Submitting mock registration form...")
                submit_btn = session.page.locator('#submit-registration-btn, button[type="submit"]').first
                await submit_btn.click()
                await session.page.wait_for_selector("#submission-receipt", timeout=10000)
                receipt = (await session.page.locator("#receipt-id").inner_text()).strip()
                await self._append_log(
                    app_id, "submitted", f"Submission confirmed! Receipt: {receipt}"
                )
                await self._update_state(
                    app_id, "submitted", final_answers=final_answers
                )
            else:
                keep_open_for_manual = True
                await self._append_log(
                    app_id,
                    "handoff",
                    "Patched approved answers in open browser. Review consent & click Submit manually.",
                )
                await self._update_state(
                    app_id,
                    "ready_for_manual_submit",
                    final_answers=final_answers,
                )

            await self._push_sse(app_id, "done", {"status": self.get_application(app_id).status})
        except asyncio.CancelledError:
            return
        except asyncio.TimeoutError:
            await self._append_log(app_id, "timeout", "Session timed out waiting for user.", level="error")
            await self._update_state(app_id, "failed", stop_reason="Approval timeout exceeded")
            await self._push_sse(app_id, "done", {"status": "failed"})
        except Exception as exc:
            await self._append_log(app_id, "error", f"Agent error: {exc}", level="error")
            await self._update_state(app_id, "failed", stop_reason=str(exc))
            await self._push_sse(app_id, "done", {"status": "failed"})
        finally:
            if not keep_open_for_manual:
                await self._close_browser(session)
                self.sessions.pop(app_id, None)

    async def resume_from_human(self, app_id: str, user_id: str) -> ApplicationOut:
        app = self.get_application(app_id, user_id=user_id)
        session = self.sessions.get(app_id)
        if app.status != "needs_human" or not session:
            raise HTTPException(
                status_code=400, detail="Application is not awaiting manual blocker resolution."
            )
        session.gate_event.set()
        return self.get_application(app_id, user_id=user_id)

    async def approve_application(
        self,
        app_id: str,
        user_id: str,
        final_answers: dict[str, str],
        consent_confirmed: bool,
    ) -> ApplicationOut:
        app = self.get_application(app_id, user_id=user_id)
        session = self.sessions.get(app_id)
        if app.status != "awaiting_approval" or not session:
            raise HTTPException(
                status_code=400, detail="Application is not in awaiting_approval state."
            )

        for f in app.form_fields:
            if f.mapping_kind == "skip_consent":
                continue
            val = final_answers.get(f.field_id, "").strip()
            if (f.required and not val) or val == "NEEDS_USER_INPUT":
                raise HTTPException(
                    status_code=400,
                    detail=f"Please provide a valid answer for '{f.label}' before approving.",
                )

        if app.is_mock and any(f.mapping_kind == "skip_consent" and f.required for f in app.form_fields):
            if not consent_confirmed:
                raise HTTPException(
                    status_code=400,
                    detail="Please confirm the event Terms & Conditions checkbox before submitting.",
                )

        session.approved_answers = final_answers
        session.consent_confirmed = consent_confirmed
        await self._update_state(app_id, "approved", final_answers=final_answers)
        session.gate_event.set()
        return self.get_application(app_id, user_id=user_id)

    async def close_handoff_browser(self, app_id: str, user_id: str) -> ApplicationOut:
        self.get_application(app_id, user_id=user_id)
        session = self.sessions.pop(app_id, None)
        if session:
            await self._close_browser(session)
        return self.get_application(app_id, user_id=user_id)

    async def cancel_application(
        self,
        app_id: str,
        reason: str = "Cancelled by user",
        user_id: str | None = None,
    ) -> ApplicationOut:
        app = self.get_application(app_id, user_id=user_id)
        session = self.sessions.get(app_id)
        if session:
            session.cancel_event.set()
            session.gate_event.set()
        if app.status in ("drafting", "awaiting_approval", "needs_human", "approved"):
            await self._append_log(app_id, "cancel", reason, level="warn")
            await self._update_state(app_id, "cancelled", stop_reason=reason)
        if session:
            await self._push_sse(app_id, "done", {"status": "cancelled"})
            if session.task and not session.task.done():
                try:
                    await asyncio.wait_for(asyncio.shield(session.task), timeout=1.5)
                except Exception:
                    session.task.cancel()
                    try:
                        await session.task
                    except BaseException:
                        pass
            self.sessions.pop(app_id, None)
            await self._close_browser(session)
        return self.get_application(app_id, user_id=user_id)

    async def shutdown_all(self) -> None:
        for app_id in list(self.sessions.keys()):
            await self.cancel_application(app_id, reason="Server shutting down")


agent_manager = AgentSessionManager()
