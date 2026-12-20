import json
import os
from typing import Any

from fastapi import HTTPException
from groq import APIConnectionError, APIStatusError, APITimeoutError, RateLimitError
from groq import Groq
from pydantic import ValidationError


def _client() -> Groq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise HTTPException(status_code=503, detail="AI service is not configured. Set GROQ_API_KEY and retry.")
    return Groq(api_key=api_key, timeout=30.0, max_retries=1)


def _completion(messages: list[dict[str, str]], json_mode: bool = True) -> str:
    try:
        response = _client().chat.completions.create(
            model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
            messages=messages,
            temperature=0.3,
            response_format={"type": "json_object"} if json_mode else None,
        )
        content = response.choices[0].message.content
        if not content:
            raise HTTPException(status_code=502, detail="AI service returned an empty response. Please retry.")
        return content
    except HTTPException:
        raise
    except RateLimitError as exc:
        raise HTTPException(status_code=429, detail="AI service is busy. Please wait and retry.") from exc
    except (APITimeoutError, APIConnectionError) as exc:
        raise HTTPException(status_code=503, detail="AI service could not be reached. Your session is preserved; retry shortly.") from exc
    except APIStatusError as exc:
        raise HTTPException(status_code=502, detail="AI service rejected the request. Your session is preserved; retry.") from exc


def _validated_json(system: str, user: str, schema: type) -> Any:
    raw = _completion([{"role": "system", "content": system}, {"role": "user", "content": user}])
    for attempt in range(2):
        try:
            return schema.model_validate_json(raw)
        except (ValidationError, ValueError):
            if attempt:
                raise HTTPException(status_code=502, detail="AI service returned invalid structured data. Please retry.")
            expected_schema = json.dumps(schema.model_json_schema())
            raw = _completion([
                {"role": "system", "content": system},
                {"role": "user", "content": user},
                {"role": "assistant", "content": raw},
                {
                    "role": "user",
                    "content": (
                        "Correct your previous response. Return one valid JSON object matching "
                        "this JSON Schema exactly. Use the correct JSON types, include all "
                        "required fields, and do not wrap the object in markdown:\n"
                        f"{expected_schema}"
                    ),
                },
            ])


def analyze_resume(target_role: str, resume_text: str):
    from app.prompts.resume_prompt import RESUME_ANALYSIS_SYSTEM
    from app.schemas.resume_schema import ResumeAnalysis

    return _validated_json(
        RESUME_ANALYSIS_SYSTEM,
        json.dumps({"target_role": target_role, "resume_text": resume_text[:30000]}),
        ResumeAnalysis,
    )


def generate_question_plan(target_role: str, summary: dict):
    from pydantic import BaseModel, Field
    from app.prompts.interviewer_prompt import QUESTION_PLAN_SYSTEM

    class QuestionItem(BaseModel):
        question_text: str = Field(min_length=8, max_length=700)
        category: str

    class Plan(BaseModel):
        questions: list[QuestionItem] = Field(min_length=8, max_length=8)

    plan = _validated_json(
        QUESTION_PLAN_SYSTEM,
        json.dumps({"target_role": target_role, "resume_summary": summary}),
        Plan,
    )
    allowed = {"project", "technical", "behavioral", "problem_solving", "role_fit"}
    return [(item.question_text.strip(), item.category if item.category in allowed else "technical") for item in plan.questions]


def evaluate_interview(target_role: str, resume_summary: dict, qa: list[dict]):
    from app.prompts.evaluation_prompt import EVALUATION_SYSTEM
    from app.schemas.evaluation_schema import EvaluationOutput

    return _validated_json(
        EVALUATION_SYSTEM,
        json.dumps({"target_role": target_role, "resume_summary": resume_summary, "questions_and_answers": qa}),
        EvaluationOutput,
    )
