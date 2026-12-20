from pydantic import BaseModel, Field


class ResumeAnalysis(BaseModel):
    candidate_summary: str = Field(max_length=1500)
    skills: list[str] = Field(default_factory=list, max_length=40)
    education: list[str] = Field(default_factory=list, max_length=20)
    experience: list[str] = Field(default_factory=list, max_length=20)
    projects: list[str] = Field(default_factory=list, max_length=20)
    certifications: list[str] = Field(default_factory=list, max_length=20)
    role_relevant_topics: list[str] = Field(default_factory=list, max_length=20)
    missing_or_unclear_information: list[str] = Field(default_factory=list, max_length=20)
