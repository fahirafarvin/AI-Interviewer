import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.interview import Interview
from app.models.hosted_video_session import HostedVideoSession
from app.models.result import Result
from app.services.beyond_presence_service import (
    end_video_session,
    sync_hosted_video_transcript,
    sync_video_transcript,
)
from app.services.interview_service import complete_interview, get_interview

router = APIRouter(tags=["results"])


@router.post("/interviews/{interview_id}/complete")
def complete(interview_id: str, db: Session = Depends(get_db)):
    interview = get_interview(db, interview_id)
    if interview.interview_mode == "video":
        if db.query(HostedVideoSession).filter_by(interview_id=interview.id).first():
            sync_hosted_video_transcript(db, interview)
        else:
            sync_video_transcript(db, interview)
    result = complete_interview(db, interview)
    if interview.interview_mode == "video":
        end_video_session(db, interview)
    return serialize_result(interview, result)


@router.get("/interviews/{interview_id}/result")
def get_result(interview_id: str, db: Session = Depends(get_db)):
    interview = get_interview(db, interview_id)
    result = db.query(Result).filter_by(interview_id=interview.id).first()
    if not result:
        raise HTTPException(status_code=404, detail="Interview report is not ready.")
    return serialize_result(interview, result)


def serialize_result(interview: Interview, result: Result):
    labels = [(85, "Strong performance"), (70, "Good performance"), (50, "Developing; more practice recommended")]
    interpretation = next((label for lower, label in labels if result.overall_score >= lower), "Needs substantial improvement")
    return {
        "candidate_name": interview.candidate_name,
        "target_role": interview.target_role,
        "interview_date": (result.created_at or interview.created_at).isoformat(),
        "interview_mode": interview.interview_mode,
        "overall_score": result.overall_score,
        "score_interpretation": interpretation,
        "scores": {
            "technical": result.technical_score,
            "relevance": result.relevance_score,
            "communication": result.communication_score,
            "problem_solving": result.problem_solving_score,
            "resume_explanation": result.resume_explanation_score,
        },
        "category_feedback": json.loads(result.category_feedback),
        "strengths": json.loads(result.strengths),
        "improvements": json.loads(result.improvements),
        "question_feedback": json.loads(result.detailed_feedback),
        "practice_topics": json.loads(result.practice_topics),
        "final_summary": result.final_summary,
        "rubric_version": result.rubric_version,
        "disclaimer": "Practice guidance only; this score does not predict an actual hiring outcome.",
    }
