from pydantic import BaseModel, Field, field_validator


class QuestionFeedback(BaseModel):
    question_id: str
    question: str
    answer: str
    score: int = Field(ge=0, le=100)
    feedback: str = Field(min_length=1, max_length=1200)


class EvaluationOutput(BaseModel):
    technical_score: int = Field(ge=0, le=100)
    relevance_score: int = Field(ge=0, le=100)
    communication_score: int = Field(ge=0, le=100)
    problem_solving_score: int = Field(ge=0, le=100)
    resume_explanation_score: int = Field(ge=0, le=100)
    strengths: list[str] = Field(min_length=1, max_length=10)
    improvements: list[str] = Field(min_length=1, max_length=10)
    category_feedback: dict[str, str]
    question_feedback: list[QuestionFeedback] = Field(min_length=1, max_length=20)
    practice_topics: list[str] = Field(default_factory=list, max_length=15)
    final_summary: str = Field(min_length=1, max_length=1600)

    @field_validator("category_feedback")
    @classmethod
    def validate_category_feedback(cls, feedback: dict[str, str]) -> dict[str, str]:
        required = {
            "technical_score",
            "relevance_score",
            "communication_score",
            "problem_solving_score",
            "resume_explanation_score",
        }
        if set(feedback) != required or any(not value.strip() for value in feedback.values()):
            raise ValueError("Evidence-based feedback is required for every scoring category.")
        return {key: value.strip()[:800] for key, value in feedback.items()}

    @field_validator("strengths", "improvements", "practice_topics")
    @classmethod
    def clean_lists(cls, values: list[str]) -> list[str]:
        return [item.strip()[:500] for item in values if item.strip()]
