from app.services.groq_service import generate_question_plan


def create_plan(target_role: str, resume_summary: dict):
    return generate_question_plan(target_role, resume_summary)
