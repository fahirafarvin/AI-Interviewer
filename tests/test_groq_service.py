import json

import pytest
from fastapi import HTTPException

from app.schemas.resume_schema import ResumeAnalysis
from app.services import groq_service


def test_invalid_model_json_retry_includes_expected_schema(monkeypatch):
    requests = []
    responses = iter([
        '{"candidate_summary": null, "skills": null}',
        ResumeAnalysis(
            candidate_summary="Python developer with project experience.",
            skills=["Python"],
        ).model_dump_json(),
    ])

    def fake_completion(messages, json_mode=True):
        requests.append(messages)
        return next(responses)

    monkeypatch.setattr(groq_service, "_completion", fake_completion)
    result = groq_service._validated_json("resume instructions", "resume input", ResumeAnalysis)

    assert result.skills == ["Python"]
    correction = requests[1][-1]["content"]
    assert "JSON Schema exactly" in correction
    assert '"candidate_summary"' in correction
    assert '"type": "string"' in correction


def test_invalid_model_json_after_correction_returns_controlled_error(monkeypatch):
    monkeypatch.setattr(groq_service, "_completion", lambda messages, json_mode=True: '{"candidate_summary": null}')

    with pytest.raises(HTTPException) as error:
        groq_service._validated_json("resume instructions", "resume input", ResumeAnalysis)

    assert error.value.status_code == 502
    assert "invalid structured data" in error.value.detail
