import pytest


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_register_login_me(client):
    r = await client.post(
        "/auth/register", json={"email": "a@b.il", "password": "secret123"}
    )
    assert r.status_code == 201
    assert r.json()["email"] == "a@b.il"

    # duplicate registration is rejected
    r2 = await client.post(
        "/auth/register", json={"email": "a@b.il", "password": "secret123"}
    )
    assert r2.status_code == 409

    login = await client.post(
        "/auth/login", data={"username": "a@b.il", "password": "secret123"}
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "a@b.il"


@pytest.mark.asyncio
async def test_wrong_password_and_bad_token(client):
    await client.post(
        "/auth/register", json={"email": "c@d.il", "password": "secret123"}
    )
    bad = await client.post(
        "/auth/login", data={"username": "c@d.il", "password": "wrong"}
    )
    assert bad.status_code == 401

    me = await client.get("/auth/me", headers={"Authorization": "Bearer nonsense"})
    assert me.status_code == 401
