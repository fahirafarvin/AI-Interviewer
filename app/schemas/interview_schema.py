from typing import Literal

from pydantic import BaseModel, Field, field_validator


class InterviewCreate(BaseModel):
    candidate_name: str = Field(min_length=1, max_length=120)
    target_role: str = Field(min_length=1, max_length=160)

    @field_validator("candidate_name", "target_role")
    @classmethod
    def trim_nonempty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value


class ModeRequest(BaseModel):
    mode: Literal["text", "video"]


class AnswerCreate(BaseModel):
    question_id: str
    answer_text: str = Field(min_length=1, max_length=12000)
    is_follow_up: bool = False
    response_duration: int | None = Field(default=None, ge=0, le=86400)

    @field_validator("answer_text")
    @classmethod
    def trim_answer(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Answer cannot be blank.")
        return value
