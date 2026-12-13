from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.symptom import SymptomQuery
from backend.models.user import User
from backend.schemas.symptom import (
    SymptomAnalysisResult,
    SymptomQueryResponse,
    SymptomRequest,
)
from backend.services.auth_service import get_current_user
from backend.services.gemini_service import (
    MEDICAL_DISCLAIMER,
    GeminiResponseError,
    GeminiService,
    GeminiUnavailableError,
    get_gemini_service,
)

router = APIRouter(prefix="/api/symptoms", tags=["Symptom Assistant"])


def _to_symptom_response(record: SymptomQuery) -> SymptomQueryResponse:
    analysis = SymptomAnalysisResult.model_validate(record.analysis_json)
    return SymptomQueryResponse(
        id=record.id,
        symptoms=record.symptoms,
        duration=record.duration,
        severity=record.severity,
        age_group=record.age_group,
        additional_notes=record.additional_notes,
        urgency_level=record.urgency_level,
        analysis=analysis,
        disclaimer=record.disclaimer,
        created_at=record.created_at,
    )


@router.post("/analyze", response_model=SymptomQueryResponse, status_code=status.HTTP_201_CREATED)
def analyze_symptoms(
    payload: SymptomRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    gemini: GeminiService = Depends(get_gemini_service),
) -> SymptomQueryResponse:
    cleaned_symptoms = [s.strip() for s in payload.symptoms if s.strip()]
    if not cleaned_symptoms:
        raise HTTPException(
            status_code=422,
            detail="Please enter at least one symptom.",
        )

    try:
        analysis = gemini.analyze_symptoms(
            symptoms=cleaned_symptoms,
            duration=payload.duration.strip(),
            severity=payload.severity.strip(),
            age_group=payload.age_group.strip() if payload.age_group else None,
            additional_notes=payload.additional_notes.strip() if payload.additional_notes else None,
        )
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

    record = SymptomQuery(
        user_id=current_user.id,
        symptoms=cleaned_symptoms,
        duration=payload.duration.strip(),
        severity=payload.severity.strip(),
        age_group=payload.age_group.strip() if payload.age_group else None,
        additional_notes=payload.additional_notes.strip() if payload.additional_notes else None,
        urgency_level=analysis.urgency_level,
        analysis_json=analysis.model_dump(),
        disclaimer=MEDICAL_DISCLAIMER,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return _to_symptom_response(record)


@router.get("", response_model=List[SymptomQueryResponse])
def list_symptom_queries(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[SymptomQueryResponse]:
    records = (
        db.query(SymptomQuery)
        .filter(SymptomQuery.user_id == current_user.id)
        .order_by(SymptomQuery.created_at.desc(), SymptomQuery.id.desc())
        .all()
    )
    return [_to_symptom_response(r) for r in records]


@router.get("/{query_id}", response_model=SymptomQueryResponse)
def get_symptom_query(
    query_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SymptomQueryResponse:
    record = (
        db.query(SymptomQuery)
        .filter(SymptomQuery.id == query_id, SymptomQuery.user_id == current_user.id)
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Symptom query not found.",
        )
    return _to_symptom_response(record)


@router.delete("/{query_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_symptom_query(
    query_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    record = (
        db.query(SymptomQuery)
        .filter(SymptomQuery.id == query_id, SymptomQuery.user_id == current_user.id)
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Symptom query not found.",
        )
    db.delete(record)
    db.commit()
