from app.schemas.resume_schema import ResumeAnalysis


class FakeProviderResponse:
    def __init__(self, value):
        self.value = value

    def json(self):
        return self.value


def test_managed_video_room_context_transcript_and_text_fallback(client, monkeypatch):
    import app.api.resume_routes as resume_routes
    import app.services.beyond_presence_service as beyond_service
    import app.services.question_service as question_service

    async def fake_resume(file, role):
        return (
            "resume.pdf",
            "Resume text with a Python project.",
            ResumeAnalysis(candidate_summary="Python project experience.", skills=["Python"]),
        )

    monkeypatch.setattr(resume_routes, "process_resume", fake_resume)
    monkeypatch.setattr(
        question_service,
        "create_plan",
        lambda role, summary: [
            (f"Question {index}: describe your work on a project.", "project")
            for index in range(1, 9)
        ],
    )
    monkeypatch.setenv("BEYOND_PRESENCE_API_KEY", "test-provider-key")
    monkeypatch.setenv("BEYOND_PRESENCE_AGENT_ID", "test-agent")
    requests = []

    def fake_bey_request(method, path, payload=None):
        requests.append((method, path, payload))
        if method == "POST" and path == "/livekit-rooms":
            return FakeProviderResponse({
                "id": "conversation-test",
                "livekit_url": "wss://livekit.example",
                "livekit_token": "temporary-token",
            })
        if method == "GET" and path.endswith("/messages"):
            return FakeProviderResponse([
                {"sender": "ai", "message": "Welcome.", "sent_at": "2026-01-01T00:00:00Z"},
                {"sender": "user", "message": "I built a Python service.", "sent_at": "2026-01-01T00:00:05Z"},
            ])
        return FakeProviderResponse({})

    monkeypatch.setattr(beyond_service, "_bey_request", fake_bey_request)
    interview_id = client.post(
        "/api/interviews",
        json={"candidate_name": "Alex", "target_role": "Python Developer"},
    ).json()["interview_id"]
    upload = client.post(
        f"/api/interviews/{interview_id}/resume",
        files={"file": ("resume.pdf", b"%PDF-1.7 placeholder", "application/pdf")},
    )
    assert upload.status_code == 200
    assert client.post(f"/api/interviews/{interview_id}/mode", json={"mode": "video"}).status_code == 200

    room = client.post(f"/api/interviews/{interview_id}/video-session")
    assert room.status_code == 200
    assert room.json()["livekit_token"] == "temporary-token"
    assert client.post(f"/api/interviews/{interview_id}/video-session/context").status_code == 202
    context_calls = [payload for method, path, payload in requests if path.endswith("/context")]
    assert any("Question 1:" in payload["text"] for payload in context_calls)
    assert context_calls[-1]["respond"] is True

    sync = client.post(f"/api/interviews/{interview_id}/video-session/sync")
    assert sync.status_code == 200
    assert sync.json()["saved_user_messages"] == 1
    fallback = client.post(f"/api/interviews/{interview_id}/mode", json={"mode": "text"})
    assert fallback.status_code == 200
    current = client.get(f"/api/interviews/{interview_id}/question").json()["question"]
    assert current["sequence_number"] == 2


def test_video_room_requires_configured_managed_agent(client, monkeypatch):
    import app.api.resume_routes as resume_routes
    import app.services.question_service as question_service

    async def fake_resume(file, role):
        return (
            "resume.pdf",
            "Resume text with a Python project.",
            ResumeAnalysis(candidate_summary="Python project experience.", skills=["Python"]),
        )

    monkeypatch.setattr(resume_routes, "process_resume", fake_resume)
    monkeypatch.setattr(question_service, "create_plan", lambda role, summary: [
        (f"Question {index}: tell me about your work.", "technical") for index in range(1, 9)
    ])
    monkeypatch.setenv("BEYOND_PRESENCE_API_KEY", "test-provider-key")
    monkeypatch.delenv("BEYOND_PRESENCE_AGENT_ID", raising=False)

    interview_id = client.post(
        "/api/interviews",
        json={"candidate_name": "Alex", "target_role": "Python Developer"},
    ).json()["interview_id"]
    client.post(
        f"/api/interviews/{interview_id}/resume",
        files={"file": ("resume.pdf", b"%PDF-1.7 placeholder", "application/pdf")},
    )
    client.post(f"/api/interviews/{interview_id}/mode", json={"mode": "video"})
    client.post(f"/api/interviews/{interview_id}/start")

    response = client.post(f"/api/interviews/{interview_id}/video-session")
    assert response.status_code == 503
    assert "BEYOND_PRESENCE_AGENT_ID" in response.json()["detail"]


def test_hosted_video_uses_personalized_agent_and_syncs_transcript(client, monkeypatch):
    import app.api.resume_routes as resume_routes
    import app.services.beyond_presence_service as beyond_service
    import app.services.question_service as question_service

    async def fake_resume(file, role):
        return (
            "resume.pdf",
            "Private raw resume text.",
            ResumeAnalysis(candidate_summary="Python project experience.", skills=["Python"]),
        )

    monkeypatch.setattr(resume_routes, "process_resume", fake_resume)
    monkeypatch.setattr(question_service, "create_plan", lambda role, summary: [
        (f"Question {index}: tell me about your work.", "technical") for index in range(1, 9)
    ])
    monkeypatch.setenv("BEYOND_PRESENCE_API_KEY", "test-provider-key")
    monkeypatch.setenv("BEYOND_PRESENCE_AGENT_ID", "template-agent")
    requests = []

    def fake_bey_request(method, path, payload=None):
        requests.append((method, path, payload))
        if method == "GET" and path == "/agents/template-agent":
            return FakeProviderResponse({
                "id": "template-agent",
                "avatar_id": "stock-avatar",
                "language": "en",
                "llm": {"type": "openai"},
            })
        if method == "POST" and path == "/agents":
            return FakeProviderResponse({"id": "hosted-agent"})
        if method == "GET" and path == "/conversations?limit=50":
            return FakeProviderResponse({"data": [{
                "id": "hosted-conversation",
                "agent_id": "hosted-agent",
                "status": {"type": "completed"},
            }]})
        if method == "GET" and path == "/conversations/hosted-conversation/messages":
            return FakeProviderResponse({"items": [
                {"sender": "ai", "message": "Welcome.", "sent_at": "2026-01-01T00:00:00Z"},
                {"sender": "user", "message": "I built a Python service.", "sent_at": "2026-01-01T00:00:05Z"},
            ]})
        return FakeProviderResponse({})

    monkeypatch.setattr(beyond_service, "_bey_request", fake_bey_request)
    interview_id = client.post(
        "/api/interviews",
        json={"candidate_name": "Alex", "target_role": "Python Developer"},
    ).json()["interview_id"]
    upload = client.post(
        f"/api/interviews/{interview_id}/resume",
        files={"file": ("resume.pdf", b"%PDF-1.7 placeholder", "application/pdf")},
    )
    assert upload.status_code == 200
    client.post(f"/api/interviews/{interview_id}/mode", json={"mode": "video"})
    assert client.post(f"/api/interviews/{interview_id}/start").status_code == 200

    hosted = client.post(f"/api/interviews/{interview_id}/hosted-video-session")
    assert hosted.status_code == 200
    assert hosted.json()["hosted_url"] == "https://bey.chat/hosted-agent"
    create_payload = next(payload for method, path, payload in requests if method == "POST" and path == "/agents")
    assert create_payload["max_session_length_minutes"] == 3
    assert "Question 1:" in create_payload["system_prompt"]
    assert "Private raw resume text." not in create_payload["system_prompt"]

    sync = client.post(f"/api/interviews/{interview_id}/hosted-video-session/sync")
    assert sync.status_code == 200
    assert sync.json() == {"conversation_found": True, "saved_user_messages": 1}
    fallback = client.post(f"/api/interviews/{interview_id}/mode", json={"mode": "text"})
    assert fallback.status_code == 200
    current = client.get(f"/api/interviews/{interview_id}/question").json()["question"]
    assert current["sequence_number"] == 2
