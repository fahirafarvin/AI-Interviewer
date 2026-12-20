from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, String, Text

from app.database.connection import Base


class Result(Base):
    __tablename__ = "results"

    id = Column(String, primary_key=True)
    interview_id = Column(String, ForeignKey("interviews.id", ondelete="CASCADE"), unique=True, nullable=False)
    overall_score = Column(Float, nullable=False)
    technical_score = Column(Float, nullable=False)
    relevance_score = Column(Float, nullable=False)
    communication_score = Column(Float, nullable=False)
    problem_solving_score = Column(Float, nullable=False)
    resume_explanation_score = Column(Float, nullable=False)
    strengths = Column(Text, nullable=False)
    improvements = Column(Text, nullable=False)
    category_feedback = Column(Text, nullable=False)
    detailed_feedback = Column(Text, nullable=False)
    practice_topics = Column(Text, nullable=False)
    final_summary = Column(Text, nullable=False)
    rubric_version = Column(String(20), nullable=False)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
