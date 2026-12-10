import os
import tempfile

# Ayarlar import sırasında okunduğu için ortam değişkenleri backend import edilmeden önce ayarlanır.
_db_file = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_db_file}"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-0123456789"
os.environ["GEMINI_API_KEY"] = "DUMMY_KEY"  # demo mod: gerçek Gemini çağrısı yapılmaz

import httpx
import pytest_asyncio

from backend.database import Base, engine
from backend.main import app
from backend.rate_limit import login_ip_limiter, login_limiter, register_limiter


@pytest_asyncio.fixture(autouse=True)
async def fresh_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    login_limiter._hits.clear()
    login_ip_limiter._hits.clear()
    register_limiter._hits.clear()
    yield


@pytest_asyncio.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def register(client, email="a@example.com", name="Ali", password="password123"):
    r = await client.post("/api/auth/register", json={"email": email, "password": password, "display_name": name})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def token(client):
    return await register(client)
