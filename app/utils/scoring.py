RUBRIC_VERSION = "1.0"
WEIGHTS = {
    "technical_score": 0.35,
    "relevance_score": 0.25,
    "communication_score": 0.20,
    "problem_solving_score": 0.15,
    "resume_explanation_score": 0.05,
}


def calculate_final_score(scores: dict[str, int | float]) -> float:
    if set(scores) != set(WEIGHTS):
        raise ValueError("All five rubric category scores are required.")
    for score in scores.values():
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not 0 <= score <= 100:
            raise ValueError("Category scores must be numbers from 0 to 100.")
    return round(sum(scores[key] * weight for key, weight in WEIGHTS.items()), 2)
