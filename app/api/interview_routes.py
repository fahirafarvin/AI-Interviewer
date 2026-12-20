from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.answer import Answer
from app.models.hosted_video_session import HostedVideoSession
from app.models.interview import Interview
from app.models.question import Question
from app.schemas.interview_schema import AnswerCreate, InterviewCreate, ModeRequest
from app.services.beyond_presence_service import (
    create_hosted_video_session,
    create_video_session,
    delete_video_session,
    send_interview_context,
    sync_hosted_video_transcript,
    sync_video_transcript,
)
from app.services.interview_service import create_interview, get_interview, start_interview, submit_answer

router = APIRouter(tags=["interviews"])


@router.post("/interviews", status_code=201)
def create(payload: InterviewCreate, db: Session = Depends(get_db)):
    interview = create_interview(db, payload.candidate_name, payload.target_role)
    return {"interview_id": interview.id, "status": interview.status}


@router.get("/interviews/{interview_id}/summary")
def summary(interview_id: str, db: Session = Depends(get_db)):
    interview = get_interview(db, interview_id)
    import json
    return {"interview_id": interview.id, "candidate_name": interview.candidate_name,
            "target_role": interview.target_role,
            "resume_summary": json.loads(interview.resume_summary) if interview.resume_summary else None}


@router.post("/interviews/{interview_id}/mode")
def set_mode(interview_id: str, payload: ModeRequest, db: Session = Depends(get_db)):
    interview = get_interview(db, interview_id)
    if interview.status == "in_progress" and interview.interview_mode == "video" and payload.mode == "text":
        if db.query(HostedVideoSession).filter_by(interview_id=interview.id).first():
            sync_hosted_video_transcript(db, interview)
        delete_video_session(db, interview.id)
        interview.interview_mode = "text"
        db.commit()
        return {"interview_id": interview.id, "mode": interview.interview_mode}
    if interview.status != "created":
        raise HTTPException(status_code=409, detail="Interview mode can only be selected before the interview starts.")
    interview.interview_mode = payload.mode
    db.commit()
    return {"interview_id": interview.id, "mode": interview.interview_mode}


@router.post("/interviews/{interview_id}/start")
def start(interview_id: str, db: Session = Depends(get_db)):
    interview = get_interview(db, interview_id)
    first = start_interview(db, interview)
    total = db.query(Question).filter_by(interview_id=interview.id).count()
    pending_follow_up = db.query(Question, Answer).join(Answer, Answer.question_id == Question.id).filter(
        Question.interview_id == interview.id,
        Answer.follow_up_question.isnot(None),
        Answer.follow_up_answer.is_(None),
    ).order_by(Question.sequence_number).first()
    if pending_follow_up:
        question, answer = pending_follow_up
        return {"status": interview.status, "question": _question_payload(
            question, total, answer.follow_up_question, is_follow_up=True,
        )}
    return {"status": interview.status, "question": _question_payload(first, total)}


@router.get("/interviews/{interview_id}/question")
def current_question(interview_id: str, db: Session = Depends(get_db)):
    interview = get_interview(db, interview_id)
    pending_follow_up = db.query(Question, Answer).join(Answer, Answer.question_id == Question.id).filter(
        Question.interview_id == interview.id,
        Answer.follow_up_question.isnot(None),
        Answer.follow_up_answer.is_(None),
    ).order_by(Question.sequence_number).first()
    if pending_follow_up:
        question, answer = pending_follow_up
        total = db.query(Question).filter_by(interview_id=interview.id).count()
        return {"question": _question_payload(question, total, answer.follow_up_question, is_follow_up=True),
                "complete": False}
    question = db.query(Question).outerjoin(Answer, Answer.question_id == Question.id).filter(
        Question.interview_id == interview.id, Answer.id.is_(None)
    ).order_by(Question.sequence_number).first()
    if not question:
        return {"question": None, "complete": True}
    total = db.query(Question).filter_by(interview_id=interview.id).count()
    return {"question": _question_payload(question, total), "complete": False}


@router.post("/interviews/{interview_id}/answer")
def answer(interview_id: str, payload: AnswerCreate, db: Session = Depends(get_db)):
    interview = get_interview(db, interview_id)
    next_question, follow_up = submit_answer(
        db, interview, payload.question_id, payload.answer_text,
        payload.response_duration, payload.is_follow_up,
    )
    total = db.query(Question).filter_by(interview_id=interview.id).count()
    if follow_up:
        question = db.query(Question).filter_by(id=payload.question_id).first()
        return {"saved": True, "follow_up": _question_payload(question, total, follow_up, is_follow_up=True),
                "complete": False, "total_questions": total}
    if next_question is None:
        return {"saved": True, "next_question": None, "complete": True, "total_questions": total}
    return {"saved": True, "next_question": _question_payload(next_question, total), "complete": False}


def _question_payload(question: Question, total: int, text: str | None = None, is_follow_up: bool = False):
    return {
        "question_id": question.id,
        "question_text": text or question.question_text,
        "category": question.category,
        "sequence_number": question.sequence_number,
        "total_questions": total,
        "is_follow_up": is_follow_up,
    }


@router.post("/interviews/{interview_id}/video-session")
def video_session(interview_id: str, db: Session = Depends(get_db)):
    interview = get_interview(db, interview_id)
    if interview.interview_mode != "video":
        raise HTTPException(status_code=409, detail="Select video mode first.")
    if interview.status == "created":
        start_interview(db, interview)
    if interview.status != "in_progress":
        raise HTTPException(status_code=409, detail="Start the interview question plan before creating a video room.")
    return create_video_session(db, interview)


@router.post("/interviews/{interview_id}/hosted-video-session")
def hosted_video_session(interview_id: str, db: Session = Depends(get_db)):
    interview = get_interview(db, interview_id)
    if interview.interview_mode != "video":
        raise HTTPException(status_code=409, detail="Select video mode first.")
    if interview.status != "in_progress":
        raise HTTPException(status_code=409, detail="Start the interview question plan before creating a hosted video interview.")
    return create_hosted_video_session(db, interview)


@router.post("/interviews/{interview_id}/hosted-video-session/sync")
def hosted_video_sync(interview_id: str, db: Session = Depends(get_db)):
    interview = get_interview(db, interview_id)
    if interview.interview_mode != "video" or interview.status != "in_progress":
        raise HTTPException(status_code=409, detail="An active hosted video interview is required.")
    return sync_hosted_video_transcript(db, interview)


@router.post("/interviews/{interview_id}/video-session/context", status_code=202)
def video_context(interview_id: str, db: Session = Depends(get_db)):
    interview = get_interview(db, interview_id)
    if interview.interview_mode != "video" or interview.status != "in_progress":
        raise HTTPException(status_code=409, detail="An active video interview is required.")
    send_interview_context(db, interview)
    return {"ready": True}


@router.post("/interviews/{interview_id}/video-session/sync")
def video_sync(interview_id: str, db: Session = Depends(get_db)):
    interview = get_interview(db, interview_id)
    if interview.interview_mode != "video" or interview.status != "in_progress":
        raise HTTPException(status_code=409, detail="An active video interview is required.")
    count = sync_video_transcript(db, interview)
    return {"saved_user_messages": count}


@router.delete("/interviews/{interview_id}", status_code=204)
def delete_interview(interview_id: str, db: Session = Depends(get_db)):
    interview = get_interview(db, interview_id)
    from app.models.video_session import VideoSession
    db.query(Answer).filter_by(interview_id=interview.id).delete(synchronize_session=False)
    db.query(Question).filter_by(interview_id=interview.id).delete(synchronize_session=False)
    db.query(VideoSession).filter_by(interview_id=interview.id).delete(synchronize_session=False)
    db.query(HostedVideoSession).filter_by(interview_id=interview.id).delete(synchronize_session=False)
    from app.models.result import Result
    db.query(Result).filter_by(interview_id=interview.id).delete(synchronize_session=False)
    db.delete(interview)
    db.commit()
    return None
