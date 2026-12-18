"""Auth: login, token verification, rate limiting."""

from fastapi.testclient import TestClient

from .conftest import TEST_PASSWORD


def test_login_wrong_password(client: TestClient):
    response = client.post("/api/v1/auth/login", json={"password": "nope"})
    assert response.status_code == 401


def test_login_success_returns_token(client: TestClient):
    response = client.post("/api/v1/auth/login", json={"password": TEST_PASSWORD})
    assert response.status_code == 200
    body = response.json()
    assert body["token"]
    assert body["expires_in"] == 3600


def test_protected_endpoint_requires_token(client: TestClient):
    assert client.get("/api/v1/users").status_code == 401
    assert client.get("/api/v1/users", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_token_grants_access(client: TestClient, auth_headers: dict):
    assert client.get("/api/v1/status", headers=auth_headers).status_code == 200


def test_login_rate_limit(client: TestClient):
    for _ in range(5):
        assert client.post("/api/v1/auth/login", json={"password": "wrong"}).status_code == 401
    # 6th attempt is blocked — even with the correct password
    assert client.post("/api/v1/auth/login", json={"password": "wrong"}).status_code == 429
    assert client.post("/api/v1/auth/login", json={"password": TEST_PASSWORD}).status_code == 429


def test_successful_login_resets_failures(client: TestClient):
    for _ in range(4):
        client.post("/api/v1/auth/login", json={"password": "wrong"})
    assert client.post("/api/v1/auth/login", json={"password": TEST_PASSWORD}).status_code == 200
    # failures were reset: wrong password now gives 401, not 429
    assert client.post("/api/v1/auth/login", json={"password": "wrong"}).status_code == 401
