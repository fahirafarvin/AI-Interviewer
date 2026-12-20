from sqlalchemy import Column, ForeignKey, Integer, String, Text, UniqueConstraint

from app.database.connection import Base


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (UniqueConstraint("interview_id", "sequence_number"),)

    id = Column(String, primary_key=True)
    interview_id = Column(String, ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False)
    question_text = Column(Text, nullable=False)
    category = Column(String(40), nullable=False)
    sequence_number = Column(Integer, nullable=False)
