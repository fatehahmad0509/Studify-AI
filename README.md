# Studify 🚀

Studify is an AI-powered study assistant: it generates flashcards and quizzes from your notes, summarizes content, solves questions from photos, and keeps motivation high with gamification (XP, levels, daily streaks, leaderboard).

---

## ✨ Features

*   **Flashcard generation:** Creates cards from text or from a photo (OCR). Cards are stored not on the server but in the **browser's `localStorage`**.
*   **Quiz:** Generates multiple-choice tests by subject, level and topic.
*   **Summarizer:** Summarizes text or a YouTube video (via its captions).
*   **Question solver:** Solves the question in a photo step by step.
*   **AI Coach:** Chat-based study coach.
*   **Gamification:** XP, levels, daily streaks and a leaderboard.
*   **Pomodoro timer:** Runs only in the browser; sessions are not saved.
*   **Daily quotas:** Limits per FREE/PLUS plan (`backend/quota_service.py`). There is no PLUS upgrade flow; for now the plan is changed manually in the database (`users.plan_type`).
*   **Authentication:** JWT (passwords hashed with bcrypt).
*   **PWA:** Can be added to the home screen. There is no offline mode.

---

## 🛠 Tech stack

*   **Backend:** FastAPI (Python 3.11+), SQLAlchemy (async) + `asyncpg`
*   **Database:** PostgreSQL (tested with Neon)
*   **AI:** Google Gemini (`google-genai`), `youtube-transcript-api` (1.x) for YouTube captions
*   **Authentication:** `python-jose` (JWT), `passlib` + `bcrypt`
*   **Frontend:** Single-file HTML/CSS/JS (`frontend/index.html`), served by FastAPI

---

## 📂 Project structure

```text
Studify-AI/
├── backend/
│   ├── main.py                  # App entry point, security headers, error handling
│   ├── config.py                # Environment variables (SECRET_KEY is required)
│   ├── database.py, models.py   # Database connection and models
│   ├── schemas.py               # Request/response schemas and input limits
│   ├── auth.py, dependencies.py # JWT and current user
│   ├── quota_service.py         # Atomic daily quota
│   ├── gamification_service.py  # XP, level, streak, leaderboard
│   ├── gemini_service.py        # Gemini integration and output validation
│   ├── upload_utils.py          # Image upload limits
│   ├── rate_limit.py            # Login/registration rate limiter
│   ├── timeutil.py              # Single time zone (Europe/Istanbul)
│   └── routes/                  # auth, flashcards, quiz, summary, solver, coach, profile
├── frontend/                    # index.html, manifest.json, sw2.js, icons/
├── tests/                       # pytest tests
├── pytest.ini
└── .env.example
```

---

## ⚙️ Setup

```bash
git clone https://github.com/fatehahmad0509/Studify-AI.git
cd Studify-AI

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

cp .env.example .env               # then fill in the .env file
```

At minimum, `.env` needs the following:

| Variable | Description |
|---|---|
| `SECRET_KEY` | **Required**, at least 32 characters. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. The app will not start with a weak or missing value. |
| `DATABASE_URL` | `postgresql+asyncpg://user:password@host/database` (`postgres://` and `postgresql://` are also accepted; parameters such as `?sslmode=...` are ignored). |
| `DATABASE_SSL` | Defaults to `true`. Set to `false` for local PostgreSQL without SSL. |
| `GEMINI_API_KEY` | If left empty, `DUMMY_KEY` or `your_gemini_api_key`, the app returns demo responses. |
| `TRUSTED_PROXY_HOPS` | Optional. If unset, it is automatically `1` on Render (when the `RENDER` variable exists) and `0` elsewhere. The number of reverse proxies in front of the app; used to find the real client IP via `X-Forwarded-For` for the registration limit. |
| `REGISTER_MAX_PER_HOUR` | Optional, default `5`. Hourly registration attempt limit per IP. |
| `CORS_ORIGINS` | Optional. If the frontend is served from a different origin, provide a JSON list; default: CORS disabled. |

Run (**from the repository root**):

```bash
uvicorn backend.main:app --reload
```

The app opens at `http://127.0.0.1:8000`. API docs: `/docs`.

---

## 🧪 Tests

```bash
pip install -r backend/requirements-dev.txt
pytest
```

Tests use a temporary SQLite database and Gemini demo mode; they make no real network calls.

---

## 🔒 Security notes

*   Login attempts are limited to 10 failed attempts per email and 30 per IP in 15 minutes. The limiter is in-memory (single process); with multiple instances, do IP-based limiting at the reverse proxy.
*   The JWT is kept in `localStorage` in the browser and is valid for 24 hours. The "Log out" button invalidates all of the user's existing tokens on the server via `POST /api/auth/logout` (`users.token_version`); there is no per-token revocation or automatic revocation on password change.
*   The type of uploaded images is verified not only by the `Content-Type` header but also by the magic bytes in the file header (JPEG, PNG, WEBP, HEIC/HEIF).
*   Gemini calls are limited to 60 seconds. The request body limit (6 MB) is applied only to requests with a `Content-Length`; also set a limit at the reverse proxy for chunked requests.
*   Without `GEMINI_API_KEY`, the app starts in demo mode and logs a warning at startup; provide a real key in production.
*   Old daily quota rows are deleted at startup and every 6 hours.
*   Registration attempts are limited to 5 per hour per IP (`REGISTER_MAX_PER_HOUR`); the limiter is in-memory. If you are behind a reverse proxy other than Render, set `TRUSTED_PROXY_HOPS` to the number of proxies (automatically `1` on Render); otherwise all users are counted as one under the proxy IP.
*   If the email is already in use during registration, 400 is returned (there is no email verification).
*   `bcrypt==3.2.0` is pinned in `backend/requirements.txt` (a version compatible with `passlib`; test password verification before upgrading).
*   There is no migration tool for schema changes; `init_db` only adds missing tables and `users` columns (on existing databases the `token_version` column is added automatically at startup; PostgreSQL only).

---

## ⚖️ License

[PolyForm Noncommercial License 1.0.0](LICENSE). You may read, learn from and use the code for non-commercial purposes; commercial use is prohibited.
