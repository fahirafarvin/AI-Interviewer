from fastapi.testclient import TestClient


def test_create_interview_rejects_blank_details(client: TestClient):
    response = client.post("/api/interviews", json={"candidate_name": " ", "target_role": "Engineer"})
    assert response.status_code == 422


def test_create_interview_trims_details(client: TestClient):
    response = client.post("/api/interviews", json={"candidate_name": "  Alex ", "target_role": " Engineer  "})
    assert response.status_code == 201
    assert response.json()["status"] == "created"


def test_homepage_serves_frontend(client: TestClient):
    response = client.get("/")
    assert response.status_code == 200
    assert "Show up ready" in response.text


def test_streamlit_health_check_returns_ok(client: TestClient):
    response = client.get("/_stcore/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_interview_api_and_practice_page_require_access(client: TestClient):
    client.cookies.clear()
    assert client.post("/api/interviews", json={"candidate_name": "Alex", "target_role": "Engineer"}).status_code == 401
    response = client.get("/practice", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"].startswith("/login")
