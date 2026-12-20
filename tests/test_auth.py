from fastapi.testclient import TestClient


def test_signup_creates_account_and_logs_user_in(client: TestClient):
    signup_page = client.get("/signup", follow_redirects=False)
    assert signup_page.status_code == 200
    assert "Create your account" in signup_page.text
    assert client.get("/login", follow_redirects=False).status_code == 200

    response = client.post(
        "/api/auth/signup",
        json={"name": "  Alex Doe ", "email": " Alex@Example.com ", "password": "SecurePass123"},
    )
    assert response.status_code == 201
    assert response.json() == {"ok": True, "name": "Alex Doe"}

    client.post("/api/auth/logout")
    assert client.get("/practice", follow_redirects=False).status_code == 303
    login = client.post(
        "/api/auth/login", json={"email": "alex@example.com", "password": "SecurePass123"}
    )
    assert login.status_code == 200
    assert client.get("/practice", follow_redirects=False).status_code == 200


def test_signup_rejects_duplicate_email_case_insensitively(client: TestClient):
    payload = {"name": "Alex", "email": "alex@example.com", "password": "SecurePass123"}
    assert client.post("/api/auth/signup", json=payload).status_code == 201
    duplicate = {**payload, "email": "ALEX@example.com"}
    assert client.post("/api/auth/signup", json=duplicate).status_code == 409


def test_login_accepts_only_matching_email_and_password(client: TestClient):
    client.cookies.clear()
    client.post(
        "/api/auth/signup",
        json={"name": "Alex", "email": "alex@example.com", "password": "SecurePass123"},
    )
    client.post("/api/auth/logout")

    wrong_password = client.post(
        "/api/auth/login", json={"email": "alex@example.com", "password": "not-the-password"}
    )
    assert wrong_password.status_code == 401

    wrong_email = client.post(
        "/api/auth/login", json={"email": "other@example.com", "password": "SecurePass123"}
    )
    assert wrong_email.status_code == 401

    correct = client.post(
        "/api/auth/login", json={"email": " ALEX@example.com ", "password": "SecurePass123"}
    )
    assert correct.status_code == 200
    assert client.get("/practice", follow_redirects=False).status_code == 200


def test_demo_grants_access_without_an_account(client: TestClient):
    client.cookies.clear()
    assert client.post("/api/auth/demo", json={}).status_code == 200
    assert client.get("/practice", follow_redirects=False).status_code == 200
