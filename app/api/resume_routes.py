from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.services.interview_service import get_interview
from app.services.resume_service import process_resume

router = APIRouter(tags=["resume"])


@router.post("/interviews/{interview_id}/resume")
async def upload_resume(interview_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    interview = get_interview(db, interview_id)
    if interview.status != "created":
        raise HTTPException(status_code=409, detail="Resume can only be uploaded before the interview starts.")
    filename, text, analysis = await process_resume(file, interview.target_role)
    interview.resume_filename = filename
    interview.resume_text = text
    interview.resume_summary = analysis.model_dump_json()
    db.commit()
    return {"filename": filename, "resume_summary": analysis.model_dump()}
