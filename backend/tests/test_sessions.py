from fastapi.testclient import TestClient
from backend.app.main import app


def test_restore_and_logout(client):
    client = TestClient(app, base_url="https://testserver")
    browser = {"X-Workspace": "1"}
    login = client.post(
        "/api/login",
        headers=browser,
        json={"name": "other", "password": "passphrase-for-tests"},
    )
    assert "HttpOnly" in login.headers["set-cookie"]
    assert client.post("/api/session").status_code == 403
    assert (
        client.post(
            "/api/session", headers={**browser, "Sec-Fetch-Site": "cross-site"}
        ).status_code
        == 403
    )
    result = client.post("/api/session", headers=browser)
    assert result.json()["token"] == login.json()["token"]
    auth = {"Authorization": "Bearer " + result.json()["token"]}
    assert client.post("/api/logout", headers=auth).is_success
    assert client.post("/api/session", headers=browser).status_code == 401
    assert client.get("/api/me", headers=auth).status_code == 401


def test_viewer_invite(client, headers):
    data = {"name": "invited-teammate"}
    assert (
        client.post("/api/invites", headers=headers("reader"), json=data).status_code
        == 403
    )
    code = client.post("/api/invites", headers=headers(), json=data).json()["code"]
    assert (
        client.get("/api/me", headers={"Authorization": "Bearer " + code}).status_code
        == 401
    )
    payload = {"code": code, "password": "test-only-passphrase"}
    assert (
        client.post("/api/join", json={**payload, "code": "invalid"}).status_code == 400
    )
    assert client.post("/api/join", json=payload).json()["role"] == "viewer"
    assert client.post("/api/join", json=payload).status_code == 409
