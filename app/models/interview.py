from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, String, Text

from app.database.connection import Base


class Interview(Base):
    __tablename__ = "interviews"

    id = Column(String, primary_key=True)
    candidate_name = Column(String(120), nullable=False)
    target_role = Column(String(160), nullable=False)
    resume_filename = Column(String(255))
    resume_text = Column(Text)
    resume_summary = Column(Text)
    interview_mode = Column(String(12))
    status = Column(String(20), nullable=False, default="created")
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime)
