from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint

from app.database.connection import Base


class Answer(Base):
    __tablename__ = "answers"
    __table_args__ = (UniqueConstraint("question_id"),)

    id = Column(String, primary_key=True)
    question_id = Column(String, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    interview_id = Column(String, ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False)
    interview_mode = Column(String(12), nullable=False)
    answer_text = Column(Text, nullable=False)
    follow_up_question = Column(Text)
    follow_up_answer = Column(Text)
    response_duration = Column(Integer)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
