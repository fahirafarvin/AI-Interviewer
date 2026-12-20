# AI Interview Practice Platform

A FastAPI and SQLite MVP for resume-aware mock interviews. It supports PDF resume analysis, Groq-powered text interviews, Beyond Presence managed video interviews, weighted evaluation, and a browser-based report.

## Run locally

1. Use Python 3.10 or newer.
2. Create and activate a virtual environment, then install dependencies:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and set `GROQ_API_KEY`. `GROQ_MODEL` is configurable; confirm it is currently available in your Groq account.
4. Start the server:

   ```powershell
   uvicorn app.main:app --reload
   ```
5. Open http://127.0.0.1:8000, create an account, or choose **Try Demo**. Interactive API docs are at `/docs`.

Accounts use salted PBKDF2 password hashes and HTTP-only session cookies. Demo access does not require an account and expires after eight hours. The SQLite database is created locally on first startup. Resume PDFs are parsed in memory and are not persisted; only the extracted text and analysis are stored with the interview. Delete a session from the UI/API to remove its records. Do not use the development server as a production deployment: configure HTTPS, account-level data ownership, rate limiting, managed private storage, and a retention policy first.

## AI and video configuration

Groq requests require `GROQ_API_KEY`. Missing credentials or provider failures return explicit errors; the app does not fabricate AI output. Model responses are parsed and validated before use. The score is calculated in Python using rubric version `1.0`.

### Beyond Presence video setup

The app uses a Beyond Presence hosted Managed Agent room, so it does not call the Growth-only `POST /v1/livekit-rooms` endpoint. A dedicated agent is created for each interview using the configured agent's avatar and voice, with the generated question plan in its instructions. The hosted room is embedded in the app; Beyond Presence processes the call and stores its transcript under its retention terms. Per-interview agents remain in the Beyond Presence account. Free-plan session and usage limits still apply.

1. In [Beyond Presence Studio](https://bey.studio), configure a Managed Agent with the avatar, voice, and LLM you want to use as the template for interview sessions.
2. Set `BEYOND_PRESENCE_API_KEY` and `BEYOND_PRESENCE_AGENT_ID` in the local `.env` to that account's API key and template agent ID. Set `GROQ_API_KEY` and `GROQ_MODEL` for this app's resume analysis, question planning, and final report.
3. Restart the FastAPI server after changing `.env`. When a candidate chooses video, the backend creates a personalized hosted agent from the template and embeds its `bey.chat` room. The question plan is sent in the agent's system instructions; the API key remains on the backend.
4. Allow microphone and camera access in the hosted player. End the call in the player, then choose **Finish interview and get feedback** in the app to sync the provider transcript and evaluate the spoken answers. The app does not record video.

The app polls the Beyond Presence conversation API for the hosted agent's transcript and uses it in the same Groq evaluation/report pipeline as text answers. Provider/API/plan failures are reported in the UI; use text mode if video cannot connect. Free-plan session limits are enforced by Beyond Presence.

## UX and tests

Screen transitions are animated without forcing the browser to scroll to the top. Test the hosted video connection with a real Beyond Presence agent; automated tests mock provider calls and cannot validate credentials, usage limits, browser permissions, or real-time audio/video.

## Tests

```powershell
pytest
```
