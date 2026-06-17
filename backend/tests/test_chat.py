import pytest


@pytest.mark.asyncio
async def test_chat_flow_persists_messages(client, auth_headers):
    conv = await client.post("/conversations", json={"title": "תיק 123"}, headers=auth_headers)
    assert conv.status_code == 201
    conv_id = conv.json()["id"]

    msg = await client.post(
        f"/conversations/{conv_id}/messages",
        json={"content": "מהי תקופת ההתיישנות בתביעה אזרחית?"},
        headers=auth_headers,
    )
    assert msg.status_code == 200
    assert msg.json()["role"] == "assistant"
    assert len(msg.json()["content"]) > 0

    history = await client.get(
        f"/conversations/{conv_id}/messages", headers=auth_headers
    )
    roles = [m["role"] for m in history.json()]
    assert roles == ["user", "assistant"]


@pytest.mark.asyncio
async def test_conversation_isolated_per_user(client, auth_headers):
    # second user cannot see first user's conversation
    conv = await client.post("/conversations", json={}, headers=auth_headers)
    conv_id = conv.json()["id"]

    await client.post(
        "/auth/register", json={"email": "other@test.il", "password": "secret123"}
    )
    login = await client.post(
        "/auth/login", data={"username": "other@test.il", "password": "secret123"}
    )
    other = {"Authorization": f"Bearer {login.json()['access_token']}"}

    r = await client.get(f"/conversations/{conv_id}/messages", headers=other)
    assert r.status_code == 404
