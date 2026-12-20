from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, String, Text

from app.database.connection import Base


class HostedVideoSession(Base):
    __tablename__ = "hosted_video_sessions"

    id = Column(String, primary_key=True)
    interview_id = Column(String, ForeignKey("interviews.id", ondelete="CASCADE"), unique=True, nullable=False)
    agent_id = Column(String, unique=True, nullable=False)
    conversation_id = Column(String, unique=True)
    status = Column(String(24), nullable=False, default="waiting")
    transcript = Column(Text, nullable=False, default="[]")
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    last_synced_at = Column(DateTime)
