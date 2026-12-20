from app.database.connection import Base, engine
from app.models.answer import Answer
from app.models.auth_session import AuthSession
from app.models.interview import Interview
from app.models.hosted_video_session import HostedVideoSession
from app.models.question import Question
from app.models.result import Result
from app.models.user import User
from app.models.video_session import VideoSession


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
