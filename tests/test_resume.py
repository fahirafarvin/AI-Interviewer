import asyncio
from io import BytesIO

import pytest
from fastapi import HTTPException, UploadFile
from pypdf import PdfWriter

from app.utils.file_validation import extract_pdf_text


def test_rejects_non_pdf_before_parsing():
    file = UploadFile(filename="resume.txt", file=BytesIO(b"not a pdf"))
    with pytest.raises(HTTPException) as error:
        asyncio.run(extract_pdf_text(file))
    assert error.value.status_code == 415


def test_detects_image_only_or_empty_text_pdf():
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(output)
    file = UploadFile(filename="scan.pdf", file=BytesIO(output.getvalue()))
    with pytest.raises(HTTPException) as error:
        asyncio.run(extract_pdf_text(file))
    assert error.value.status_code == 422
