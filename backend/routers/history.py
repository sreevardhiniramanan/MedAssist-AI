from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.chat import ChatSession
from backend.models.report import MedicalReport
from backend.models.symptom import SymptomQuery
from backend.models.user import User
from backend.routers.reports import _to_report_response
from backend.routers.symptoms import _to_symptom_response
from backend.schemas.chat import ChatSessionDetail
from backend.schemas.history import HistoryItem, HistoryListResponse
from backend.services.auth_service import get_current_user

router = APIRouter(prefix="/api/history", tags=["User History"])


def _matches_date(dt, date_from: Optional[date], date_to: Optional[date]) -> bool:
    d = dt.date()
    if date_from and d < date_from:
        return False
    if date_to and d > date_to:
        return False
    return True


def _matches_search(query: Optional[str], *fields: str) -> bool:
    if not query:
        return True
    needle = query.strip().lower()
    if not needle:
        return True
    return any(needle in (f or "").lower() for f in fields)


@router.get("", response_model=HistoryListResponse)
def get_user_history(
    category: str = Query(default="all", pattern="^(all|chatbot|report|symptom)$"),
    search: Optional[str] = Query(default=None, max_length=120),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> HistoryListResponse:
    items: List[HistoryItem] = []

    if category in ("all", "chatbot"):
        sessions = (
            db.query(ChatSession)
            .filter(ChatSession.user_id == current_user.id)
            .all()
        )
        for session in sessions:
            if not _matches_date(session.updated_at, date_from, date_to):
                continue
            full_text = " ".join(m.content for m in session.messages)
            if not _matches_search(search, session.title, full_text):
                continue
            last_msg = session.messages[-1].content if session.messages else "No messages"
            items.append(
                HistoryItem(
                    id=session.id,
                    category="chatbot",
                    title=session.title,
                    summary=last_msg[:180] + ("..." if len(last_msg) > 180 else ""),
                    badge=f"{len(session.messages)} messages",
                    created_at=session.updated_at,
                    metadata={"session_id": session.id, "message_count": len(session.messages)},
                )
            )

    if category in ("all", "report"):
        reports = (
            db.query(MedicalReport)
            .filter(MedicalReport.user_id == current_user.id)
            .all()
        )
        for report in reports:
            if not _matches_date(report.created_at, date_from, date_to):
                continue
            data = report.summary_json or {}
            overall = data.get("overall_summary", "")
            report_type = data.get("report_type", "Medical Report")
            if not _matches_search(search, report.filename, report_type, overall):
                continue
            items.append(
                HistoryItem(
                    id=report.id,
                    category="report",
                    title=report.filename,
                    summary=overall[:180] + ("..." if len(overall) > 180 else ""),
                    badge=report_type,
                    created_at=report.created_at,
                    metadata={"report_id": report.id, "page_count": report.page_count},
                )
            )

    if category in ("all", "symptom"):
        queries = (
            db.query(SymptomQuery)
            .filter(SymptomQuery.user_id == current_user.id)
            .all()
        )
        for record in queries:
            if not _matches_date(record.created_at, date_from, date_to):
                continue
            symptoms_str = ", ".join(record.symptoms)
            analysis = record.analysis_json or {}
            summary_text = analysis.get("summary", "")
            if not _matches_search(search, symptoms_str, summary_text, record.duration, record.severity):
                continue
            items.append(
                HistoryItem(
                    id=record.id,
                    category="symptom",
                    title=symptoms_str,
                    summary=summary_text[:180] + ("..." if len(summary_text) > 180 else ""),
                    badge=record.urgency_level.replace("_", " ").title(),
                    created_at=record.created_at,
                    metadata={
                        "symptom_query_id": record.id,
                        "duration": record.duration,
                        "severity": record.severity,
                        "urgency_level": record.urgency_level,
                    },
                )
            )

    items.sort(key=lambda item: item.created_at, reverse=True)
    return HistoryListResponse(total=len(items), items=items)


@router.get("/{category}/{item_id}")
def get_history_record_detail(
    category: str,
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if category == "chatbot":
        session = (
            db.query(ChatSession)
            .filter(ChatSession.id == item_id, ChatSession.user_id == current_user.id)
            .first()
        )
        if not session:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat record not found.")
        return {
            "category": "chatbot",
            "record": ChatSessionDetail.model_validate(session).model_dump(mode="json"),
        }

    if category == "report":
        report = (
            db.query(MedicalReport)
            .filter(MedicalReport.id == item_id, MedicalReport.user_id == current_user.id)
            .first()
        )
        if not report:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report record not found.")
        return {
            "category": "report",
            "record": _to_report_response(report).model_dump(mode="json"),
        }

    if category == "symptom":
        query = (
            db.query(SymptomQuery)
            .filter(SymptomQuery.id == item_id, SymptomQuery.user_id == current_user.id)
            .first()
        )
        if not query:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Symptom record not found.")
        return {
            "category": "symptom",
            "record": _to_symptom_response(query).model_dump(mode="json"),
        }

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Category must be 'chatbot', 'report', or 'symptom'.",
    )
