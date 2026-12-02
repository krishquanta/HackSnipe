# HackSnipe

> Human-in-the-loop AI hackathon copilot: discovers and ranks hackathons, arbitrates overlapping events by prize pool and participation perks, checks `.ics` schedule conflicts, drafts registration answers in a live headed Playwright browser, pauses for human approval, and exports `.ics` deadline reminders.

## Features
- **Clean Home & Light/Dark Theme:** Monochrome editorial landing page with persistent Light/Dark mode toggle.
- **Per-User Auth & Fillable Profile:** Account sign-in, interactive skill/interest selectors, dropdowns, and an optional secondary PDF resume auto-fill powered by Gemini (`google-genai`, including scanned PDF fallback).
- **Prize & Perks Overlap Arbitration:** Compares concurrent hackathons by cash prize value plus participation goods (GPUs, hardware kits, cloud/API credits, swag) and highlights the top pick per time slot.
- **Calendar Guard (`.ics`):** Upload a personal `.ics` calendar (or test with [sample_schedule.ics](sample_schedule.ics)) for UTC conflict detection, and export 3-milestone `.ics` reminders (`VALARM`).
- **Draft-Mode Playwright Agent:** Headed Chromium fills forms live with SSE audit logs, halts on CAPTCHA/login/payment walls (`needs_human` + re-scan), never auto-ticks consent boxes, and pauses before submit for approval.

## Tech Stack
- **Backend:** FastAPI (Python 3.14+), SQLite, `google-genai` (`gemini-3.5-flash-lite` + `gemini-4-hydrogen`), Playwright, `pypdf`, `icalendar`
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS v4

---

## Setup (From Clean Clone)

### 1. Environment Variables
```powershell
Copy-Item .env.example .env
```
Edit `.env` and set `GEMINI_API_KEY` (and optionally `HACKSNIPE_REAL_FORM_URL`).

### 2. Backend Setup
```powershell
python -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
backend\.venv\Scripts\playwright.exe install chromium
```

Start the backend (run without `--reload` on Windows to preserve `ProactorEventLoop` and in-memory Playwright sessions):
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 3. Frontend Setup
```powershell
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```
Open `http://127.0.0.1:5173`.

---

## Verification
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
cd frontend; npm run build
```
