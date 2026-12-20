import os
from io import BytesIO

from fastapi import HTTPException, UploadFile
from pypdf import PdfReader
from pypdf.errors import PdfReadError


def max_upload_bytes() -> int:
    try:
        megabytes = int(os.getenv("MAX_UPLOAD_SIZE_MB", "5"))
    except ValueError as exc:
        raise RuntimeError("MAX_UPLOAD_SIZE_MB must be a positive integer.") from exc
    if megabytes < 1:
        raise RuntimeError("MAX_UPLOAD_SIZE_MB must be a positive integer.")
    return megabytes * 1024 * 1024


async def extract_pdf_text(file: UploadFile) -> tuple[str, str]:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail="Upload a PDF file.")
    content = await file.read(max_upload_bytes() + 1)
    if len(content) > max_upload_bytes():
        raise HTTPException(status_code=413, detail="PDF exceeds the 5 MB upload limit.")
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded PDF is empty.")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="The file is not a valid PDF.")
    try:
        reader = PdfReader(BytesIO(content), strict=True)
        if reader.is_encrypted:
            raise HTTPException(status_code=415, detail="Encrypted PDFs are not supported. Upload an unlocked PDF.")
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except HTTPException:
        raise
    except (PdfReadError, ValueError, OSError) as exc:
        raise HTTPException(status_code=400, detail="The PDF could not be read. Please upload a valid, text-based PDF.") from exc
    normalized = " ".join(text.split())
    if len(normalized) < 40:
        raise HTTPException(
            status_code=422,
            detail="This PDF contains too little selectable text. Scanned/image-only PDFs are unsupported; OCR may be added later.",
        )
    return normalized[:30000], file.filename[:255]
