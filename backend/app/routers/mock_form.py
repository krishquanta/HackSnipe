from html import escape
import uuid
from fastapi import APIRouter, Form, Query
from fastapi.responses import HTMLResponse

from app.db import get_conn

router = APIRouter(tags=["mock-form"])


@router.get("/mock-form", response_class=HTMLResponse)
async def render_mock_form(
    event_id: str = Query(default="evt-mock-summit"),
    simulate_captcha: int = Query(default=0),
) -> HTMLResponse:
    event_title = "HackSnipe AI Agents Summit (Mock Demo)"
    with get_conn() as conn:
        row = conn.execute("SELECT title FROM events WHERE id = ?", (event_id,)).fetchone()
        if row:
            event_title = row["title"]

    captcha_block = ""
    if simulate_captcha == 1:
        captcha_block = """
        <div id="mock-captcha-box" data-hacksnipe-captcha="active"
             style="border:1px solid #f59e0b;background:#451a03;padding:14px;border-radius:8px;margin:16px 0;">
          <strong style="color:#fcd34d;">Security Check (Simulated CAPTCHA Gate)</strong>
          <p style="margin:6px 0;font-size:13px;color:#fde68a;">
            Please verify you are human before continuing.
          </p>
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;color:#fff;">
            <input type="checkbox" id="captcha-human-check"
              onchange="document.getElementById('mock-captcha-box').setAttribute('data-hacksnipe-captcha', this.checked ? 'solved' : 'active');" />
            I am human
          </label>
        </div>
        """

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>{escape(event_title)} — Registration</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; background:#0f172a; color:#e2e8f0; margin:0; padding:32px; }}
    .card {{ max-width:640px; margin:0 auto; background:#1e293b; border:1px solid #334155; border-radius:12px; padding:28px; }}
    h1 {{ margin-top:0; font-size:22px; color:#f8fafc; }}
    .sub {{ color:#94a3b8; font-size:14px; margin-bottom:20px; }}
    label {{ display:block; font-size:13px; font-weight:600; margin:14px 0 6px; color:#cbd5e1; }}
    input[type=text], input[type=email], input[type=url], select, textarea {{
      width:100%; box-sizing:border-box; padding:10px 12px; border-radius:8px;
      border:1px solid #475569; background:#0f172a; color:#f8fafc; font-size:14px;
    }}
    textarea {{ min-height:90px; resize:vertical; }}
    .consent {{ display:flex; align-items:center; gap:10px; margin:18px 0; font-weight:500; }}
    .consent input {{ width:auto; }}
    button {{ background:#6366f1; color:#fff; border:none; border-radius:8px; padding:12px 20px; font-size:15px; font-weight:600; cursor:pointer; }}
    button:hover {{ background:#4f46e5; }}
  </style>
</head>
<body>
  <div class="card">
    <span style="font-size:11px;text-transform:uppercase;letter-spacing:0.08em;color:#818cf8;font-weight:700;">Mock Registration Portal</span>
    <h1>{escape(event_title)}</h1>
    <p class="sub">Local test target for HackSnipe live DOM filling, approval pause, and submission.</p>

    {captcha_block}

    <form method="POST" action="/mock-form/submit">
      <input type="hidden" name="event_id" value="{escape(event_id)}" />

      <label for="full_name">Full Name *</label>
      <input id="full_name" name="full_name" type="text" required placeholder="Alex Developer" />

      <label for="email">Email Address *</label>
      <input id="email" name="email" type="email" required placeholder="alex@example.edu" />

      <label for="college">College / University *</label>
      <input id="college" name="college" type="text" required placeholder="Your university or organization" />

      <label for="grad_year">Graduation Year</label>
      <input id="grad_year" name="grad_year" type="text" placeholder="2027" />

      <label for="github_url">GitHub Profile URL</label>
      <input id="github_url" name="github_url" type="url" placeholder="https://github.com/username" />

      <label for="skills">Technical Skills</label>
      <input id="skills" name="skills" type="text" placeholder="Python, PyTorch, FastAPI, React" />

      <label for="track">Preferred Track *</label>
      <select id="track" name="track" required>
        <option value="">Select a track</option>
        <option value="AI Agents">AI Agents</option>
        <option value="Developer Tools">Developer Tools</option>
        <option value="Full-Stack Automation">Full-Stack Automation</option>
      </select>

      <label for="why_join">Why do you want to join this hackathon? (max 100 words) *</label>
      <textarea id="why_join" name="why_join" required placeholder="Share your motivation..."></textarea>

      <label for="proud_project">Describe a technical project you are proud of (max 120 words) *</label>
      <textarea id="proud_project" name="proud_project" required placeholder="What did you build and what impact did it have?"></textarea>

      <label for="tshirt_size">T-Shirt Size (XS, S, M, L, XL) *</label>
      <input id="tshirt_size" name="tshirt_size" type="text" required placeholder="e.g. M or L" />

      <label class="consent" for="consent_terms">
        <input id="consent_terms" name="consent_terms" type="checkbox" required />
        I agree to the Hackathon Code of Conduct and Rules *
      </label>

      <button type="submit" id="submit-registration-btn">Submit Registration</button>
    </form>
  </div>
</body>
</html>"""
    return HTMLResponse(content=html)


@router.post("/mock-form/submit", response_class=HTMLResponse)
async def submit_mock_form(
    event_id: str = Form(default="evt-mock-summit"),
    full_name: str = Form(...),
    email: str = Form(...),
    college: str = Form(...),
    grad_year: str = Form(default=""),
    github_url: str = Form(default=""),
    skills: str = Form(default=""),
    track: str = Form(...),
    why_join: str = Form(...),
    proud_project: str = Form(...),
    tshirt_size: str = Form(...),
    consent_terms: str = Form(...),
) -> HTMLResponse:
    receipt_id = f"HS-{uuid.uuid4().hex[:8].upper()}"
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Registration Confirmed — {escape(receipt_id)}</title>
  <style>
    body {{ font-family: system-ui, sans-serif; background:#0f172a; color:#e2e8f0; padding:40px; }}
    .box {{ max-width:560px; margin:0 auto; background:#064e3b; border:1px solid #10b981; border-radius:12px; padding:28px; }}
    h1 {{ margin-top:0; color:#ecfdf5; }}
    .meta {{ background:#022c22; padding:14px; border-radius:8px; font-size:13px; line-height:1.6; }}
  </style>
</head>
<body>
  <div class="box" id="submission-receipt">
    <h1>Registration Submitted!</h1>
    <p>Confirmation Receipt: <strong id="receipt-id">{escape(receipt_id)}</strong></p>
    <div class="meta">
      <div><strong>Event:</strong> {escape(event_id)}</div>
      <div><strong>Applicant:</strong> {escape(full_name)} ({escape(email)})</div>
      <div><strong>College:</strong> {escape(college)} | <strong>Track:</strong> {escape(track)} | <strong>T-Shirt:</strong> {escape(tshirt_size)}</div>
    </div>
  </div>
</body>
</html>"""
    return HTMLResponse(content=html)
