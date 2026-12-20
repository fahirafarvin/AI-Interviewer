from starlette.concurrency import run_in_threadpool

from app.services.groq_service import analyze_resume
from app.utils.file_validation import extract_pdf_text


async def process_resume(file, target_role: str):
    text, filename = await extract_pdf_text(file)
    analysis = await run_in_threadpool(analyze_resume, target_role, text)
    return filename, text, analysis
