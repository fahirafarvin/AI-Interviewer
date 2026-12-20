import pytest

from app.utils.scoring import calculate_final_score


def test_weighted_score_uses_backend_rubric():
    scores = {
        "technical_score": 80,
        "relevance_score": 60,
        "communication_score": 90,
        "problem_solving_score": 70,
        "resume_explanation_score": 100,
    }
    assert calculate_final_score(scores) == 76.5


@pytest.mark.parametrize("scores", [
    {"technical_score": 101, "relevance_score": 0, "communication_score": 0, "problem_solving_score": 0, "resume_explanation_score": 0},
    {"technical_score": True, "relevance_score": 0, "communication_score": 0, "problem_solving_score": 0, "resume_explanation_score": 0},
    {},
])
def test_rejects_invalid_score_input(scores):
    with pytest.raises(ValueError):
        calculate_final_score(scores)
