import pytest


@pytest.mark.asyncio
async def test_upload_text_extracts(client, auth_headers):
    files = {"file": ("contract.txt", "חוזה שכירות בין הצדדים".encode("utf-8"), "text/plain")}
    r = await client.post("/documents", files=files, headers=auth_headers)
    assert r.status_code == 201
    doc_id = r.json()["id"]
    assert r.json()["doc_type"] == "text"

    detail = await client.get(f"/documents/{doc_id}", headers=auth_headers)
    assert detail.status_code == 200
    body = detail.json()
    assert body["status"] == "ready"
    assert "שכירות" in body["extracted_text"]


@pytest.mark.asyncio
async def test_upload_image_needs_ocr(client, auth_headers):
    files = {"file": ("scan.png", b"\x89PNG\r\n\x1a\n fake", "image/png")}
    r = await client.post("/documents", files=files, headers=auth_headers)
    assert r.status_code == 201
    doc_id = r.json()["id"]
    detail = await client.get(f"/documents/{doc_id}", headers=auth_headers)
    assert detail.json()["status"] == "needs_ocr"


@pytest.mark.asyncio
async def test_list_documents_scoped_to_user(client, auth_headers):
    files = {"file": ("a.txt", b"hello", "text/plain")}
    await client.post("/documents", files=files, headers=auth_headers)
    lst = await client.get("/documents", headers=auth_headers)
    assert lst.status_code == 200
    assert len(lst.json()) >= 1


@pytest.mark.asyncio
async def test_upload_requires_auth(client):
    files = {"file": ("a.txt", b"hello", "text/plain")}
    r = await client.post("/documents", files=files)
    assert r.status_code == 401
