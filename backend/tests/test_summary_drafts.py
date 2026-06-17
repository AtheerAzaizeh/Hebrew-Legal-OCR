import pytest


async def _upload_ready(client, headers, name, text):
    files = {"file": (name, text.encode("utf-8"), "text/plain")}
    r = await client.post("/documents", files=files, headers=headers)
    assert r.status_code == 201
    return r.json()["id"]


@pytest.mark.asyncio
async def test_summarize_document(client, auth_headers):
    doc_id = await _upload_ready(
        client,
        auth_headers,
        "contract.txt",
        "חוזה שכירות בין משכיר לשוכר. " * 60,
    )
    r = await client.post(f"/documents/{doc_id}/summarize", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["summary"] and body["key_points"] and body["risks"]
    assert body["document_id"] == doc_id

    # idempotent: GET returns the same stored summary
    g = await client.get(f"/documents/{doc_id}/summary", headers=auth_headers)
    assert g.status_code == 200
    assert g.json()["id"] == body["id"]


@pytest.mark.asyncio
async def test_summary_404_before_generation(client, auth_headers):
    doc_id = await _upload_ready(client, auth_headers, "d.txt", "טקסט קצר")
    g = await client.get(f"/documents/{doc_id}/summary", headers=auth_headers)
    assert g.status_code == 404


@pytest.mark.asyncio
async def test_summarize_requires_owner(client, auth_headers):
    doc_id = await _upload_ready(client, auth_headers, "d.txt", "טקסט")
    await client.post("/auth/register", json={"email": "x@y.il", "password": "secret123"})
    login = await client.post("/auth/login", data={"username": "x@y.il", "password": "secret123"})
    other = {"Authorization": f"Bearer {login.json()['access_token']}"}
    r = await client.post(f"/documents/{doc_id}/summarize", headers=other)
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_generate_and_list_draft(client, auth_headers):
    r = await client.post(
        "/drafts",
        json={
            "doc_type": "חוזה שכירות",
            "parties": "משכיר: דוד; שוכר: רותי",
            "facts": "דירת 3 חדרים, שכירות ל-12 חודשים",
        },
        headers=auth_headers,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["content"]
    assert body["doc_type"] == "חוזה שכירות"
    draft_id = body["id"]

    lst = await client.get("/drafts", headers=auth_headers)
    assert any(d["id"] == draft_id for d in lst.json())

    one = await client.get(f"/drafts/{draft_id}", headers=auth_headers)
    assert one.status_code == 200


@pytest.mark.asyncio
async def test_draft_requires_auth(client):
    r = await client.post("/drafts", json={"doc_type": "חוזה"})
    assert r.status_code == 401
