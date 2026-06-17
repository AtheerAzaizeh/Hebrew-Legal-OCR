"""Pytest fixtures.

Runs the app against a temp file-based SQLite DB (file-based so the upload
background task, which opens its own session/connection, shares the same data).
Env vars are set BEFORE importing app modules so the engine binds to SQLite and
the stub LLM provider is used.
"""
from __future__ import annotations

import os
import tempfile

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_tmp_db.name}"
os.environ["LLM_PROVIDER"] = "stub"
os.environ["LOCAL_STORAGE_DIR"] = tempfile.mkdtemp(prefix="storage_")
os.environ["JWT_SECRET"] = "test-secret"

import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.core.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest_asyncio.fixture(autouse=True)
async def _create_schema():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def auth_headers(client):
    await client.post(
        "/auth/register", json={"email": "lawyer@test.il", "password": "secret123"}
    )
    resp = await client.post(
        "/auth/login",
        data={"username": "lawyer@test.il", "password": "secret123"},
    )
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
