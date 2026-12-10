import asyncio
import io
from datetime import date, timedelta

import pytest
from jose import jwt
from sqlalchemy import select

from backend import gamification_service
from backend.config import Settings
from backend.database import async_session_maker
from backend.gemini_service import AIServiceError, GeminiService, _extract_json, gemini_service
from backend.models import Quota, User
from backend.schemas import QuizQuestion

from .conftest import auth, register

QUIZ = {"subject": "Math", "grade_level": "9", "topic": "Numbers", "question_count": 3}


# ---------- Authentication ----------

async def test_register_login_and_validation(client):
    bad = await client.post("/api/auth/register", json={"email": "x@example.com", "password": "short", "display_name": "X"})
    assert bad.status_code == 422
    bad = await client.post("/api/auth/register", json={"email": "x@example.com", "password": "a" * 80, "display_name": "X"})
    assert bad.status_code == 422
    bad = await client.post("/api/auth/register", json={"email": "x@example.com", "password": "password123", "display_name": "x" * 51})
    assert bad.status_code == 422

    await register(client, email="Ali@Example.com")
    dup = await client.post("/api/auth/register", json={"email": "ali@example.com", "password": "password123", "display_name": "Y"})
    assert dup.status_code == 400
    ok = await client.post("/api/auth/login", json={"email": "ALI@example.com", "password": "password123"})
    assert ok.status_code == 200


async def test_login_rate_limit(client):
    await register(client)
    for _ in range(10):
        r = await client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong-password"})
        assert r.status_code == 401
    r = await client.post("/api/auth/login", json={"email": "a@example.com", "password": "password123"})
    assert r.status_code == 429


async def test_token_requires_exp_and_valid_signature(client, token):
    from backend.config import get_settings
    s = get_settings()
    no_exp = jwt.encode({"sub": "1"}, s.secret_key, algorithm=s.algorithm)
    assert (await client.get("/api/profile/", headers=auth(no_exp))).status_code == 401
    forged = jwt.encode({"sub": "1", "exp": 9999999999}, "supersecret", algorithm=s.algorithm)
    assert (await client.get("/api/profile/", headers=auth(forged))).status_code == 401
    assert (await client.get("/api/profile/", headers=auth(token))).status_code == 200


def test_weak_secret_key_rejected():
    with pytest.raises(Exception):
        Settings(secret_key="supersecret", _env_file=None)
    with pytest.raises(Exception):
        Settings(secret_key="short", _env_file=None)
    Settings(secret_key="x" * 40, _env_file=None)


async def test_security_headers_and_no_cors(client):
    r = await client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "content-security-policy" in r.headers
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "access-control-allow-origin" not in r.headers


# ---------- Kota ----------

async def test_quota_limit_and_refund_on_ai_failure(client, token, monkeypatch):
    async def boom(*a, **k):
        raise AIServiceError("down")
    monkeypatch.setattr(gemini_service, "generate_quiz", boom)
    r = await client.post("/api/quiz/generate", json=QUIZ, headers=auth(token))
    assert r.status_code == 502
    quotas = (await client.get("/api/profile/", headers=auth(token))).json()["quotas"]
    assert quotas["quiz_count"] == 0  # iade edildi

    monkeypatch.undo()
    assert (await client.post("/api/quiz/generate", json=QUIZ, headers=auth(token))).status_code == 200
    r = await client.post("/api/quiz/generate", json=QUIZ, headers=auth(token))  # FREE limit: 1
    assert r.status_code == 429
    assert r.json()["detail"]["quota_type"] == "quiz_count"


async def test_quota_is_atomic_under_concurrency(client, token):
    results = await asyncio.gather(*[
        client.post("/api/quiz/generate", json=QUIZ, headers=auth(token)) for _ in range(5)
    ])
    codes = sorted(r.status_code for r in results)
    assert codes.count(200) == 1, codes
    assert codes.count(429) == 4, codes


async def test_input_bounds(client, token):
    r = await client.post("/api/flashcards/generate", json={"notes_text": "n", "count": 500}, headers=auth(token))
    assert r.status_code == 422
    r = await client.post("/api/quiz/generate", json={**QUIZ, "question_count": 999}, headers=auth(token))
    assert r.status_code == 422
    r = await client.post("/api/summary/create", json={"content": "x", "content_type": "file"}, headers=auth(token))
    assert r.status_code == 422
    r = await client.post("/api/coach/chat", json={"message": "m" * 3000}, headers=auth(token))
    assert r.status_code == 422


PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


async def test_upload_rejects_content_type_spoofing(client, token):
    r = await client.post("/api/solver/solve", files={"file": ("a.png", b"<html>not an image</html>", "image/png")}, headers=auth(token))
    assert r.status_code == 415
    # The declared type must match the actual content
    r = await client.post("/api/solver/solve", files={"file": ("a.jpg", PNG_BYTES, "image/jpeg")}, headers=auth(token))
    assert r.status_code == 415
    quotas = (await client.get("/api/profile/", headers=auth(token))).json()["quotas"]
    assert quotas["image_upload_count"] == 0


def test_sniff_image_type():
    from backend.upload_utils import sniff_image_type
    assert sniff_image_type(b"\xff\xd8\xff\xe0" + b"0" * 8) == "image/jpeg"
    assert sniff_image_type(PNG_BYTES) == "image/png"
    assert sniff_image_type(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"
    assert sniff_image_type(b"\x00\x00\x00\x18ftypheic" + b"0" * 8) == "image/heic"
    assert sniff_image_type(b"GIF89a....") is None


async def test_logout_revokes_existing_tokens(client, token):
    other = (await client.post("/api/auth/login", json={"email": "a@example.com", "password": "password123"})).json()["access_token"]
    assert (await client.get("/api/profile/", headers=auth(token))).status_code == 200
    assert (await client.post("/api/auth/logout", headers=auth(token))).status_code == 204
    assert (await client.get("/api/profile/", headers=auth(token))).status_code == 401
    assert (await client.get("/api/profile/", headers=auth(other))).status_code == 401
    # Logging in again yields a new, valid token
    fresh = (await client.post("/api/auth/login", json={"email": "a@example.com", "password": "password123"})).json()["access_token"]
    assert (await client.get("/api/profile/", headers=auth(fresh))).status_code == 200


async def test_cleanup_old_quotas_removes_only_stale_rows(client, token):
    from backend.database import cleanup_old_quotas
    from backend.timeutil import today

    async with async_session_maker() as s:
        s.add(Quota(user_id=1, date=today() - timedelta(days=5)))
        s.add(Quota(user_id=1, date=today()))
        await s.commit()
    await cleanup_old_quotas()
    async with async_session_maker() as s:
        dates = [q.date for q in (await s.execute(select(Quota))).scalars()]
    assert dates == [today()]


async def test_upload_validation(client, token):
    r = await client.post("/api/solver/solve", files={"file": ("a.txt", b"hello", "text/plain")}, headers=auth(token))
    assert r.status_code == 415
    big = io.BytesIO(b"0" * (5 * 1024 * 1024 + 10))
    r = await client.post("/api/solver/solve", files={"file": ("a.png", big, "image/png")}, headers=auth(token))
    assert r.status_code == 413
    r = await client.post("/api/solver/solve", files={"file": ("a.png", PNG_BYTES, "image/png")}, headers=auth(token))
    assert r.status_code == 200
    assert set(r.json()) == {"solution", "xp_notification"}
    # Rejected uploads must not consume quota
    quotas = (await client.get("/api/profile/", headers=auth(token))).json()["quotas"]
    assert quotas["image_upload_count"] == 1


async def test_summary_non_youtube_url_is_400_and_refunded(client, token, monkeypatch):
    monkeypatch.setattr(gemini_service, "client", object())  # leave demo mode; fails without touching the network
    r = await client.post("/api/summary/create", json={"content": "https://example.com/x", "content_type": "url"}, headers=auth(token))
    assert r.status_code == 400
    quotas = (await client.get("/api/profile/", headers=auth(token))).json()["quotas"]
    assert quotas["summary_count"] == 0


# ---------- Gamification ----------

async def _user_id(email="a@example.com"):
    async with async_session_maker() as db:
        return (await db.execute(select(User.id).where(User.email == email))).scalar_one()


async def test_profile_read_does_not_touch_streak(client, token):
    for _ in range(3):
        p = (await client.get("/api/profile/", headers=auth(token))).json()
        assert p["user"]["streak_count"] == 0
    async with async_session_maker() as db:
        u = (await db.execute(select(User))).scalar_one()
        assert u.last_action_date is None


async def test_streak_progression(client, token, monkeypatch):
    uid = await _user_id()
    day = date(2026, 1, 10)
    monkeypatch.setattr(gamification_service, "today", lambda: day)

    async def act():
        async with async_session_maker() as db:
            return await gamification_service.add_xp(uid, 10, db)

    assert (await act())["streak_count"] == 1
    assert (await act())["streak_count"] == 1          # same day
    day = date(2026, 1, 11)
    assert (await act())["streak_count"] == 2          # next day
    day = date(2026, 1, 14)
    # After a gap: reads as 0, returns to 1 on activity
    async with async_session_maker() as db:
        u = (await db.execute(select(User))).scalar_one()
        assert gamification_service.effective_streak(u) == 0
    assert (await act())["streak_count"] == 1


async def test_level_up_and_leaderboard(client, token, monkeypatch):
    t2 = await register(client, email="b@example.com", name="<b>Bob</b>")
    uid_a, uid_b = await _user_id("a@example.com"), await _user_id("b@example.com")
    async with async_session_maker() as db:
        r = await gamification_service.add_xp(uid_a, 250, db)
        assert r["leveled_up"] and r["level"] == 3
        await gamification_service.add_xp(uid_b, 50, db)
    lb = (await client.get("/api/profile/leaderboard", headers=auth(t2))).json()
    assert [e["xp_points"] for e in lb["leaders"]] == [250, 50]
    assert lb["user_rank"] == 2
    assert [e["is_current_user"] for e in lb["leaders"]] == [False, True]
    assert lb["leaders"][1]["display_name"] == "<b>Bob</b>"  # raw data; the client does the escaping


# ---------- AI output ----------

def test_extract_json_variants():
    assert _extract_json('```json\n[{"a": 1}]\n```', list) == [{"a": 1}]
    assert _extract_json('Sure! Here: [{"a": 1}] hope that helps', list) == [{"a": 1}]
    with pytest.raises(AIServiceError):
        _extract_json("no json at all", list)
    with pytest.raises(AIServiceError):
        _extract_json('{"a": 1}', list)


async def test_generate_quiz_validates_model_output(monkeypatch):
    svc = GeminiService()
    svc.client = object()
    good = {"question": "q", "options": ["a", "b", "c", "d"], "correct_answer": 2, "explanation": "e"}
    bad = [
        {"question": "q", "options": ["a", "b"], "correct_answer": 0},
        {"question": "q", "options": ["a", "b", "c", "d"], "correct_answer": 9},
        {"question": "q", "options": ["a", "b", "c", "d"], "correct_answer": True},
        "string",
    ]
    import json

    async def fake(_):
        return json.dumps([*bad, good])
    monkeypatch.setattr(svc, "_generate", fake)
    out = await svc.generate_quiz("s", "g", "t", 5)
    assert out == [good]
    QuizQuestion(**out[0])

    async def only_bad(_):
        return json.dumps(bad)
    monkeypatch.setattr(svc, "_generate", only_bad)
    with pytest.raises(AIServiceError):
        await svc.generate_quiz("s", "g", "t", 5)


async def test_generate_flashcards_empty_is_error(monkeypatch):
    svc = GeminiService()
    svc.client = object()

    async def empty(_):
        return "[]"
    monkeypatch.setattr(svc, "_generate", empty)
    with pytest.raises(AIServiceError):
        await svc.generate_flashcards("notlar", 5)


def test_youtube_id_extraction():
    svc = GeminiService()
    assert svc._extract_youtube_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=1") == "dQw4w9WgXcQ"
    assert svc._extract_youtube_id("https://youtu.be/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert svc._extract_youtube_id("https://example.com") == ""


# ---------- Post-audit regression tests ----------

async def test_docs_page_gets_cdn_friendly_csp(client):
    docs = await client.get("/docs")
    assert "cdn.jsdelivr.net" in docs.headers["content-security-policy"]
    api = await client.get("/api/health")
    assert "cdn.jsdelivr.net" not in api.headers["content-security-policy"]


def test_failure_limiter_sweeps_stale_keys(monkeypatch):
    from backend import rate_limit

    now = [1000.0]
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: now[0])
    limiter = rate_limit.FailureLimiter(max_failures=3, window=60)
    for i in range(100):
        limiter.record_failure(f"x{i}@example.com")
    now[0] += 120  # window elapsed; keys that are never queried again must not stay in memory
    limiter.record_failure("yeni@example.com")
    assert list(limiter._hits) == ["yeni@example.com"]


async def test_register_rate_limit_per_ip(client):
    for i in range(5):
        await register(client, email=f"u{i}@example.com")
    r = await client.post("/api/auth/register", json={"email": "u9@example.com", "password": "password123", "display_name": "X"})
    assert r.status_code == 429


async def test_client_ip_uses_trusted_forwarded_entry():
    from types import SimpleNamespace
    from backend.rate_limit import client_ip
    req = SimpleNamespace(headers={"x-forwarded-for": "6.6.6.6, 1.2.3.4"}, client=SimpleNamespace(host="10.0.0.1"))
    assert client_ip(req, 0) == "10.0.0.1"
    assert client_ip(req, 1) == "1.2.3.4"  # the forged left-hand entry is ignored
    assert client_ip(SimpleNamespace(headers={}, client=SimpleNamespace(host="10.0.0.1")), 1) == "10.0.0.1"


async def test_login_ip_limit_across_emails(client):
    # A single IP trying different emails is blocked even without hitting the per-email limit.
    for i in range(30):
        r = await client.post("/api/auth/login", json={"email": f"u{i}@example.com", "password": "wrong-password"})
        assert r.status_code == 401
    r = await client.post("/api/auth/login", json={"email": "other@example.com", "password": "wrong-password"})
    assert r.status_code == 429


async def test_oversized_body_rejected(client):
    r = await client.post("/api/auth/login", content=b"x" * (6 * 1024 * 1024 + 1), headers={"Content-Type": "application/json"})
    assert r.status_code == 413


def test_proxy_hops_default_depends_on_render(monkeypatch):
    from backend.config import Settings
    monkeypatch.delenv("TRUSTED_PROXY_HOPS", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    assert Settings(_env_file=None).trusted_proxy_hops == 0
    monkeypatch.setenv("RENDER", "true")
    assert Settings(_env_file=None).trusted_proxy_hops == 1  # ayar yok: Render'da otomatik 1
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "2")
    assert Settings(_env_file=None).trusted_proxy_hops == 2  # an explicit setting always takes precedence
