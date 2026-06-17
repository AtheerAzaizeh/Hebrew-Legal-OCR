import json
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import func, select

from app.core.db import SessionLocal
from app.models.tables import LegalCorpus, LegalCorpusChunk
from app.services.corpus_ingest import ingest_records

SEED_FILE = Path(__file__).parent.parent / "ingestion" / "seed_corpus.jsonl"


def _seed_records():
    return [json.loads(line) for line in SEED_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest_asyncio.fixture
async def seeded():
    async with SessionLocal() as db:
        added = await ingest_records(db, _seed_records())
    return added


@pytest.mark.asyncio
async def test_ingest_creates_corpus_and_chunks(seeded):
    assert seeded >= 5
    async with SessionLocal() as db:
        corpus_n = (await db.execute(select(func.count()).select_from(LegalCorpus))).scalar()
        chunk_n = (await db.execute(select(func.count()).select_from(LegalCorpusChunk))).scalar()
    assert corpus_n >= 5
    assert chunk_n >= 5


@pytest.mark.asyncio
async def test_ingest_is_idempotent(seeded):
    async with SessionLocal() as db:
        added_again = await ingest_records(db, _seed_records())
    assert added_again == 0


@pytest.mark.asyncio
async def test_chat_scope_law_returns_law_sources(client, auth_headers, seeded):
    conv = await client.post("/conversations", json={}, headers=auth_headers)
    conv_id = conv.json()["id"]
    msg = await client.post(
        f"/conversations/{conv_id}/messages",
        json={"content": "מהי תקופת ההתיישנות בתביעה אזרחית?", "scope": "law"},
        headers=auth_headers,
    )
    assert msg.status_code == 200
    sources = msg.json()["sources"]
    assert sources, "expected law sources"
    assert all(s["type"] == "law" for s in sources)
    # the limitations statute should rank at the top for a limitations question
    assert "התיישנות" in sources[0]["title"]


@pytest.mark.asyncio
async def test_analyze_mode_returns_sources(client, auth_headers, seeded):
    conv = await client.post("/conversations", json={}, headers=auth_headers)
    conv_id = conv.json()["id"]
    msg = await client.post(
        f"/conversations/{conv_id}/messages",
        json={"content": "נתח את חובות תום הלב בכריתת חוזה", "scope": "law", "mode": "analyze"},
        headers=auth_headers,
    )
    assert msg.status_code == 200
    body = msg.json()
    assert body["content"]
    assert body["sources"] and body["sources"][0]["type"] == "law"


@pytest.mark.asyncio
async def test_scope_both_merges_documents_and_law(client, auth_headers, seeded):
    files = {"file": ("my_lease.txt", "הסכם שכירות פרטי שלי לדירה.".encode("utf-8"), "text/plain")}
    await client.post("/documents", files=files, headers=auth_headers)

    conv = await client.post("/conversations", json={}, headers=auth_headers)
    conv_id = conv.json()["id"]
    msg = await client.post(
        f"/conversations/{conv_id}/messages",
        json={"content": "מה הדין לגבי שכירות?", "scope": "both"},
        headers=auth_headers,
    )
    assert msg.status_code == 200
    types = {s["type"] for s in msg.json()["sources"]}
    assert "law" in types  # knowledge base contributes
