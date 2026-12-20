from app.schemas.evaluation_schema import EvaluationOutput
from app.schemas.resume_schema import ResumeAnalysis


def test_text_interview_flow_saves_answers_and_returns_weighted_report(client, monkeypatch):
    import app.api.resume_routes as resume_routes
    import app.services.interview_service as interview_service
    import app.services.question_service as question_service

    async def fake_resume(file, role):
        return _resume_result(role)

    monkeypatch.setattr(resume_routes, "process_resume", fake_resume)
    monkeypatch.setattr(
        question_service,
        "create_plan",
        lambda role, summary: [(f"Question {index}: tell me about your work.", "technical") for index in range(1, 9)],
    )

    def fake_evaluation(role, summary, qa):
        return EvaluationOutput(
            technical_score=80,
            relevance_score=60,
            communication_score=90,
            problem_solving_score=70,
            resume_explanation_score=100,
            category_feedback={
                "technical_score": "Correct core concepts.",
                "relevance_score": "Answers addressed the prompts.",
                "communication_score": "Responses were clear.",
                "problem_solving_score": "Reasoning needed more detail.",
                "resume_explanation_score": "Project details were specific.",
            },
            strengths=["Clear project explanations."],
            improvements=["Add more detail to reasoning."],
            question_feedback=[
                {
                    "question_id": item["question_id"],
                    "question": item["question"],
                    "answer": item["answer"],
                    "score": 80,
                    "feedback": "Relevant response.",
                }
                for item in qa
            ],
            practice_topics=["System design"],
            final_summary="A good practice session.",
        )

    monkeypatch.setattr(interview_service, "evaluate_interview", fake_evaluation)
    created = client.post(
        "/api/interviews",
        json={"candidate_name": "Alex", "target_role": "Python Developer"},
    ).json()
    interview_id = created["interview_id"]

    upload = client.post(
        f"/api/interviews/{interview_id}/resume",
        files={"file": ("resume.pdf", b"%PDF-1.7 placeholder", "application/pdf")},
    )
    assert upload.status_code == 200
    assert client.post(f"/api/interviews/{interview_id}/mode", json={"mode": "text"}).status_code == 200

    first = client.post(f"/api/interviews/{interview_id}/start").json()["question"]
    assert first["sequence_number"] == 1
    first_answer = client.post(
        f"/api/interviews/{interview_id}/answer",
        json={"question_id": first["question_id"], "answer_text": "I designed the service."},
    )
    assert first_answer.status_code == 200
    assert first_answer.json()["follow_up"]["question_id"] == first["question_id"]
    resumed = client.get(f"/api/interviews/{interview_id}/question").json()["question"]
    assert resumed["is_follow_up"] is True
    assert resumed["question_id"] == first["question_id"]
    duplicate = client.post(
        f"/api/interviews/{interview_id}/answer",
        json={"question_id": first["question_id"], "answer_text": "duplicate"},
    )
    assert duplicate.status_code == 409
    follow_up_answer = client.post(
        f"/api/interviews/{interview_id}/answer",
        json={"question_id": first["question_id"], "answer_text": "Here is the concrete example and context.", "is_follow_up": True},
    )
    assert follow_up_answer.status_code == 200
    assert follow_up_answer.json()["next_question"]["sequence_number"] == 2

    for sequence in range(2, 9):
        current = client.get(f"/api/interviews/{interview_id}/question").json()["question"]
        assert current["sequence_number"] == sequence
        response = client.post(
            f"/api/interviews/{interview_id}/answer",
            json={"question_id": current["question_id"], "answer_text": f"This detailed answer describes my approach, the decisions I made, the constraints I considered, what I learned from the outcome, and the measurable result for interview question number {sequence}."},
        )
        assert response.status_code == 200

    report = client.post(f"/api/interviews/{interview_id}/complete")
    assert report.status_code == 200
    assert report.json()["overall_score"] == 76.5
    assert report.json()["category_feedback"]["technical_score"] == "Correct core concepts."
    assert client.post(f"/api/interviews/{interview_id}/complete").json() == report.json()
    assert client.get(f"/api/interviews/{interview_id}/result").status_code == 200
    assert client.delete(f"/api/interviews/{interview_id}").status_code == 204
    assert client.get(f"/api/interviews/{interview_id}/result").status_code == 404


def _resume_result(role):
    return (
        "resume.pdf",
        "Candidate has Python project experience.",
        ResumeAnalysis(
            candidate_summary=f"Candidate preparing for {role}.",
            skills=["Python"],
            education=[],
            experience=[],
            projects=["A Python service"],
            certifications=[],
            role_relevant_topics=["API design"],
            missing_or_unclear_information=[],
        ),
    )
