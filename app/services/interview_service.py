from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.answer import Answer
from app.models.interview import Interview
from app.models.question import Question
from app.models.result import Result
from app.services.groq_service import evaluate_interview
from app.utils.scoring import RUBRIC_VERSION, calculate_final_score


def get_interview(db: Session, interview_id: str) -> Interview:
    interview = db.get(Interview, interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found.")
    return interview


def create_interview(db: Session, name: str, role: str) -> Interview:
    interview = Interview(id=str(uuid4()), candidate_name=name, target_role=role)
    db.add(interview)
    db.commit()
    db.refresh(interview)
    return interview


def start_interview(db: Session, interview: Interview) -> Question:
    if interview.status not in {"created", "in_progress"}:
        raise HTTPException(status_code=409, detail="This interview cannot be started in its current state.")
    if not interview.resume_summary:
        raise HTTPException(status_code=409, detail="Upload and analyze a resume before starting.")
    if not interview.interview_mode:
        raise HTTPException(status_code=409, detail="Choose an interview mode before starting.")
    questions = db.query(Question).filter_by(interview_id=interview.id).order_by(Question.sequence_number).all()
    if not questions:
        from app.services.question_service import create_plan
        import json

        plan = create_plan(interview.target_role, json.loads(interview.resume_summary))
        questions = [
            Question(id=f"q_{uuid4().hex}", interview_id=interview.id, question_text=text, category=category, sequence_number=index)
            for index, (text, category) in enumerate(plan, 1)
        ]
        db.add_all(questions)
    interview.status = "in_progress"
    db.commit()
    pending_follow_up = db.query(Question).join(Answer, Answer.question_id == Question.id).filter(
        Question.interview_id == interview.id,
        Answer.follow_up_question.isnot(None),
        Answer.follow_up_answer.is_(None),
    ).order_by(Question.sequence_number).first()
    if pending_follow_up:
        return pending_follow_up
    current = db.query(Question).outerjoin(Answer, Answer.question_id == Question.id).filter(
        Question.interview_id == interview.id, Answer.id.is_(None)
    ).order_by(Question.sequence_number).first()
    if not current:
        raise HTTPException(status_code=409, detail="All interview questions have already been answered.")
    return current


def submit_answer(
    db: Session,
    interview: Interview,
    question_id: str,
    answer_text: str,
    duration: int | None,
    is_follow_up: bool = False,
):
    if interview.status != "in_progress":
        raise HTTPException(status_code=409, detail="Interview is not accepting answers.")
    question = db.query(Question).filter_by(id=question_id, interview_id=interview.id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found for this interview.")
    existing = db.query(Answer).filter_by(question_id=question_id).first()
    if existing:
        if not is_follow_up or not existing.follow_up_question or existing.follow_up_answer is not None:
            raise HTTPException(status_code=409, detail="An answer has already been submitted for this question.")
        existing.follow_up_answer = answer_text
        db.commit()
        next_question = db.query(Question).filter(
            Question.interview_id == interview.id, Question.sequence_number > question.sequence_number
        ).order_by(Question.sequence_number).first()
        return next_question, None
    if is_follow_up:
        raise HTTPException(status_code=409, detail="There is no follow-up question awaiting an answer.")
    current = db.query(Question).outerjoin(Answer, Answer.question_id == Question.id).filter(
        Question.interview_id == interview.id, Answer.id.is_(None)
    ).order_by(Question.sequence_number).first()
    if not current or current.id != question_id:
        raise HTTPException(status_code=409, detail="Submit an answer to the current question.")
    follow_up = "Could you share a specific example or add a little more detail?"
    needs_follow_up = len(answer_text.split()) < 20
    db.add(Answer(
        id=str(uuid4()), question_id=question_id, interview_id=interview.id,
        interview_mode=interview.interview_mode, answer_text=answer_text,
        follow_up_question=follow_up if needs_follow_up else None,
        response_duration=duration,
    ))
    db.commit()
    if needs_follow_up:
        return question, follow_up
    next_question = db.query(Question).filter(
        Question.interview_id == interview.id, Question.sequence_number > question.sequence_number
    ).order_by(Question.sequence_number).first()
    return next_question, None


def complete_interview(db: Session, interview: Interview) -> Result:
    existing = db.query(Result).filter_by(interview_id=interview.id).first()
    if existing:
        return existing
    if interview.status != "in_progress":
        raise HTTPException(status_code=409, detail="Only an active interview can be completed.")
    questions = db.query(Question).filter_by(interview_id=interview.id).order_by(Question.sequence_number).all()
    if not questions:
        raise HTTPException(status_code=409, detail="The interview has no questions.")
    answers = {answer.question_id: answer for answer in db.query(Answer).filter_by(interview_id=interview.id).all()}
    if not any(question.id in answers for question in questions):
        raise HTTPException(status_code=409, detail="Submit at least one answer before completing the interview.")
    qa = [
        {"question_id": question.id, "question": question.question_text, "category": question.category,
         "answer": (
             answers[question.id].answer_text
             + (f"\nFollow-up response: {answers[question.id].follow_up_answer}" if answers[question.id].follow_up_answer else "")
             if question.id in answers else "[Unanswered]"
         )}
        for question in questions
    ]
    import json
    evaluation = evaluate_interview(interview.target_role, json.loads(interview.resume_summary), qa)
    if {item.question_id for item in evaluation.question_feedback} != {item["question_id"] for item in qa}:
        raise HTTPException(status_code=502, detail="AI service returned incomplete question feedback. Please retry.")
    scores = {
        "technical_score": evaluation.technical_score,
        "relevance_score": evaluation.relevance_score,
        "communication_score": evaluation.communication_score,
        "problem_solving_score": evaluation.problem_solving_score,
        "resume_explanation_score": evaluation.resume_explanation_score,
    }
    detailed = [item.model_dump() for item in evaluation.question_feedback]
    result = Result(
        id=str(uuid4()), interview_id=interview.id,
        overall_score=calculate_final_score(scores), **scores,
        strengths=json.dumps(evaluation.strengths), improvements=json.dumps(evaluation.improvements),
        category_feedback=json.dumps(evaluation.category_feedback),
        detailed_feedback=json.dumps(detailed), practice_topics=json.dumps(evaluation.practice_topics),
        final_summary=evaluation.final_summary, rubric_version=RUBRIC_VERSION,
    )
    interview.status = "completed"
    interview.completed_at = datetime.now(timezone.utc)
    db.add(result)
    db.commit()
    db.refresh(result)
    return result
