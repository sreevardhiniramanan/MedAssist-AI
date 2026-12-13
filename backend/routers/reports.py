from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from backend.core.config import get_settings
from backend.database import get_db
from backend.models.report import MedicalReport
from backend.models.user import User
from backend.schemas.report import (
    MedicalReportListItem,
    MedicalReportResponse,
    ReportAnalysisSummary,
)
from backend.services.auth_service import get_current_user
from backend.services.gemini_service import (
    MEDICAL_DISCLAIMER,
    GeminiResponseError,
    GeminiService,
    GeminiUnavailableError,
    get_gemini_service,
)
from backend.services.pdf_service import (
    PDFValidationError,
    extract_text_from_pdf,
    validate_medical_report,
)

router = APIRouter(prefix="/api/reports", tags=["Medical Report Analyzer"])


def _to_report_response(report: MedicalReport) -> MedicalReportResponse:
    summary = ReportAnalysisSummary.model_validate(report.summary_json)
    preview = (
        report.extracted_text[:600] + ("..." if len(report.extracted_text) > 600 else "")
    )
    return MedicalReportResponse(
        id=report.id,
        filename=report.filename,
        page_count=report.page_count,
        extracted_text_preview=preview,
        summary=summary,
        disclaimer=report.disclaimer,
        created_at=report.created_at,
    )


@router.post("/analyze", response_model=MedicalReportResponse, status_code=status.HTTP_201_CREATED)
async def analyze_report(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    gemini: GeminiService = Depends(get_gemini_service),
) -> MedicalReportResponse:
    settings = get_settings()
    filename = (file.filename or "report.pdf").strip()

    try:
        file_bytes = await file.read()
        page_count, extracted_text = extract_text_from_pdf(
            file_bytes=file_bytes,
            filename=filename,
            max_bytes=settings.max_pdf_bytes,
        )
    except PDFValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    try:
        validate_medical_report(extracted_text=extracted_text, filename=filename)
    except PDFValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    try:
        summary = gemini.analyze_medical_report(extracted_text=extracted_text, filename=filename)
    except GeminiUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except GeminiResponseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    report = MedicalReport(
        user_id=current_user.id,
        filename=filename[:255],
        page_count=page_count,
        extracted_text=extracted_text,
        summary_json=summary.model_dump(),
        disclaimer=MEDICAL_DISCLAIMER,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return _to_report_response(report)


@router.get("", response_model=List[MedicalReportListItem])
def list_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[MedicalReportListItem]:
    reports = (
        db.query(MedicalReport)
        .filter(MedicalReport.user_id == current_user.id)
        .order_by(MedicalReport.created_at.desc(), MedicalReport.id.desc())
        .all()
    )
    items: List[MedicalReportListItem] = []
    for report in reports:
        data = report.summary_json or {}
        items.append(
            MedicalReportListItem(
                id=report.id,
                filename=report.filename,
                page_count=report.page_count,
                report_type=data.get("report_type", "Medical Report"),
                overall_summary=data.get("overall_summary", ""),
                created_at=report.created_at,
            )
        )
    return items


@router.get("/{report_id}", response_model=MedicalReportResponse)
def get_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MedicalReportResponse:
    report = (
        db.query(MedicalReport)
        .filter(MedicalReport.id == report_id, MedicalReport.user_id == current_user.id)
        .first()
    )
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medical report analysis not found.",
        )
    return _to_report_response(report)


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    report = (
        db.query(MedicalReport)
        .filter(MedicalReport.id == report_id, MedicalReport.user_id == current_user.id)
        .first()
    )
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medical report analysis not found.",
        )
    db.delete(report)
    db.commit()
