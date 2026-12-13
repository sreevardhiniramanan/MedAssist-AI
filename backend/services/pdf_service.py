from typing import Tuple

import pymupdf


class PDFValidationError(ValueError):
    """Raised when an uploaded file is not a valid or readable PDF."""


def validate_medical_report(extracted_text: str, filename: str) -> None:
    """Reject unrelated documents before they are sent to the medical-report analyzer."""
    text = " ".join(extracted_text.lower().split())
    filename_lower = filename.lower()

    resume_terms = (
        "resume",
        "curriculum vitae",
        "work experience",
        "employment history",
        "professional experience",
        "professional summary",
        "education",
        "bachelor",
        "master of",
        "references",
        "linkedin",
        "career objective",
        "skills",
    )
    resume_score = sum(
        2 if term in filename_lower else 1
        for term in resume_terms
        if term in text or term in filename_lower
    )

    medical_terms = (
        "patient",
        "lab report",
        "laboratory",
        "medical report",
        "blood",
        "hemoglobin",
        "wbc",
        "cbc",
        "glucose",
        "hba1c",
        "cholesterol",
        "creatinine",
        "platelet",
        "thyroid",
        "lipid",
        "mg/dl",
        "mmol/l",
        "urinalysis",
        "specimen",
        "pathology",
        "radiology",
        "diagnosis",
        "test result",
        "reference range",
        "normal range",
        "findings",
        "impression",
        "ct scan",
        "mri",
        "x-ray",
        "ultrasound",
        "discharge summary",
        "prescription",
        "medication",
        "physician",
        "hospital",
        "patient id",
        "medical record",
    )
    medical_score = sum(1 for term in medical_terms if term in text)

    unrelated_terms = (
        "invoice",
        "receipt",
        "purchase order",
        "contract",
        "proposal",
        "balance sheet",
        "academic thesis",
        "chapter",
    )
    unrelated_score = sum(1 for term in unrelated_terms if term in text or term in filename_lower)

    if (
        resume_score >= 3
        or ("resume" in filename_lower and unrelated_score == 0)
        or ("curriculum vitae" in filename_lower)
        or (resume_score > 0 and medical_score == 0)
    ):
        raise PDFValidationError(
            "This PDF appears to be a resume or curriculum vitae, not a medical report. "
            "Please upload a laboratory, radiology, imaging, discharge, or other clinical report."
        )

    if medical_score == 0:
        raise PDFValidationError(
            "This PDF does not appear to be a medical report. "
            "Please upload a laboratory, radiology, imaging, discharge, or other clinical report."
        )

    if unrelated_score > 0 and medical_score < 3:
        raise PDFValidationError(
            "This PDF does not appear to be a medical report. "
            "Please upload a laboratory, radiology, imaging, discharge, or other clinical report."
        )


def extract_text_from_pdf(file_bytes: bytes, filename: str, max_bytes: int) -> Tuple[int, str]:
    """Validate a PDF payload and extract plain text using PyMuPDF.

    Returns (page_count, extracted_text).
    """
    if not file_bytes:
        raise PDFValidationError("The uploaded file is empty.")

    if len(file_bytes) > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise PDFValidationError(f"File exceeds the maximum allowed size of {max_mb} MB.")

    if not filename.lower().endswith(".pdf") or not file_bytes.lstrip().startswith(b"%PDF-"):
        raise PDFValidationError("Invalid file format. Please upload a valid PDF (.pdf) document.")

    try:
        doc = pymupdf.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise PDFValidationError("Unable to open the PDF file. It may be corrupted or password-protected.") from exc

    try:
        if doc.needs_pass:
            raise PDFValidationError("Password-protected PDFs are not supported. Please upload an unlocked PDF.")

        page_count = len(doc)
        if page_count == 0:
            raise PDFValidationError("The uploaded PDF contains zero pages.")

        pages_text = []
        for idx, page in enumerate(doc, start=1):
            text = (page.get_text("text") or "").strip()
            if text:
                pages_text.append(f"--- Page {idx} ---\n{text}")

        combined = "\n\n".join(pages_text).strip()
        if not combined or len(combined) < 20:
            raise PDFValidationError(
                "No readable text could be extracted from this PDF. If it is a scanned image PDF, please upload a text-based PDF report."
            )

        return page_count, combined
    finally:
        doc.close()
