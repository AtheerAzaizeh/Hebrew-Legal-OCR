import pytest


@pytest.mark.asyncio
async def test_translate_text(client, auth_headers):
    r = await client.post(
        "/translate",
        json={"text": "חוזה שכירות", "source_lang": "he", "target_lang": "ar"},
        headers=auth_headers,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["translated_text"]
    assert body["source_lang"] == "he" and body["target_lang"] == "ar"

    lst = await client.get("/translate", headers=auth_headers)
    assert any(t["id"] == body["id"] for t in lst.json())


@pytest.mark.asyncio
async def test_translate_requires_text_or_document(client, auth_headers):
    r = await client.post(
        "/translate",
        json={"source_lang": "he", "target_lang": "en"},
        headers=auth_headers,
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_translate_rejects_same_language(client, auth_headers):
    r = await client.post(
        "/translate",
        json={"text": "טקסט", "source_lang": "he", "target_lang": "he"},
        headers=auth_headers,
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_translate_document(client, auth_headers):
    files = {"file": ("doc.txt", "הסכם מכר".encode("utf-8"), "text/plain")}
    up = await client.post("/documents", files=files, headers=auth_headers)
    doc_id = up.json()["id"]
    r = await client.post(
        "/translate",
        json={"document_id": doc_id, "source_lang": "he", "target_lang": "en"},
        headers=auth_headers,
    )
    assert r.status_code == 201
    assert r.json()["document_id"] == doc_id
    assert r.json()["translated_text"]


@pytest.mark.asyncio
async def test_translate_requires_auth(client):
    r = await client.post(
        "/translate", json={"text": "x", "source_lang": "he", "target_lang": "ar"}
    )
    assert r.status_code == 401
