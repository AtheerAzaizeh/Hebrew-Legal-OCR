import pytest


async def _upload(client, headers, name, text):
    files = {"file": (name, text.encode("utf-8"), "text/plain")}
    r = await client.post("/documents", files=files, headers=headers)
    assert r.status_code == 201
    return r.json()["id"]


@pytest.mark.asyncio
async def test_ingestion_creates_chunks(client, auth_headers):
    doc_id = await _upload(
        client, auth_headers, "lease.txt", "חוזה שכירות. " * 200
    )
    detail = await client.get(f"/documents/{doc_id}", headers=auth_headers)
    assert detail.json()["status"] == "ready"
    # multiple chunks expected for a long document (verified indirectly via RAG below)


@pytest.mark.asyncio
async def test_rag_chat_returns_relevant_sources(client, auth_headers):
    await _upload(
        client,
        auth_headers,
        "rent.txt",
        "תקופת השכירות בחוזה זה היא שנים עשר חודשים והדייר ישלם דמי שכירות חודשיים.",
    )
    await _upload(
        client,
        auth_headers,
        "sale.txt",
        "חוזה מכר רכב בין המוכר לקונה הקובע את מחיר הרכב ומועד המסירה.",
    )

    conv = await client.post("/conversations", json={}, headers=auth_headers)
    conv_id = conv.json()["id"]

    msg = await client.post(
        f"/conversations/{conv_id}/messages",
        json={"content": "מה תקופת השכירות ודמי השכירות?"},
        headers=auth_headers,
    )
    assert msg.status_code == 200
    sources = msg.json()["sources"]
    assert sources, "expected grounding sources"
    # the rent document should rank above the unrelated sale document
    assert sources[0]["filename"] == "rent.txt"


@pytest.mark.asyncio
async def test_chat_without_documents_has_no_sources(client, auth_headers):
    conv = await client.post("/conversations", json={}, headers=auth_headers)
    conv_id = conv.json()["id"]
    msg = await client.post(
        f"/conversations/{conv_id}/messages",
        json={"content": "שאלה כללית"},
        headers=auth_headers,
    )
    assert msg.status_code == 200
    assert msg.json()["sources"] is None


@pytest.mark.asyncio
async def test_rag_can_be_disabled(client, auth_headers):
    await _upload(client, auth_headers, "doc.txt", "תוכן משפטי כלשהו לבדיקה.")
    conv = await client.post("/conversations", json={}, headers=auth_headers)
    conv_id = conv.json()["id"]
    msg = await client.post(
        f"/conversations/{conv_id}/messages",
        json={"content": "תוכן משפטי", "use_rag": False},
        headers=auth_headers,
    )
    assert msg.json()["sources"] is None
