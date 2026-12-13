from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.core.config import get_settings
from backend.database import check_db_connection, get_db
from backend.models.chat import ChatMessage, ChatSession
from backend.models.report import MedicalReport
from backend.models.symptom import SymptomQuery
from backend.models.user import User
from backend.schemas.history import DashboardOverviewResponse, HistoryItem
from backend.services.auth_service import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=DashboardOverviewResponse)
def get_dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardOverviewResponse:
    settings = get_settings()

    total_chat_sessions = (
        db.query(func.count(ChatSession.id))
        .filter(ChatSession.user_id == current_user.id)
        .scalar()
        or 0
    )
    total_chat_messages = (
        db.query(func.count(ChatMessage.id))
        .join(ChatSession, ChatMessage.session_id == ChatSession.id)
        .filter(ChatSession.user_id == current_user.id)
        .scalar()
        or 0
    )
    total_reports = (
        db.query(func.count(MedicalReport.id))
        .filter(MedicalReport.user_id == current_user.id)
        .scalar()
        or 0
    )
    total_symptom_queries = (
        db.query(func.count(SymptomQuery.id))
        .filter(SymptomQuery.user_id == current_user.id)
        .scalar()
        or 0
    )

    recent_items: List[HistoryItem] = []

    chats = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc())
        .limit(4)
        .all()
    )
    for session in chats:
        last_msg = session.messages[-1].content if session.messages else "New conversation"
        recent_items.append(
            HistoryItem(
                id=session.id,
                category="chatbot",
                title=session.title,
                summary=last_msg[:140] + ("..." if len(last_msg) > 140 else ""),
                badge=f"{len(session.messages)} messages",
                created_at=session.updated_at,
                metadata={"session_id": session.id},
            )
        )

    reports = (
        db.query(MedicalReport)
        .filter(MedicalReport.user_id == current_user.id)
        .order_by(MedicalReport.created_at.desc())
        .limit(4)
        .all()
    )
    for report in reports:
        summary_data = report.summary_json or {}
        overall = summary_data.get("overall_summary", "Medical report analysis")
        recent_items.append(
            HistoryItem(
                id=report.id,
                category="report",
                title=report.filename,
                summary=overall[:140] + ("..." if len(overall) > 140 else ""),
                badge=summary_data.get("report_type", "PDF Report"),
                created_at=report.created_at,
                metadata={"report_id": report.id, "page_count": report.page_count},
            )
        )

    symptoms = (
        db.query(SymptomQuery)
        .filter(SymptomQuery.user_id == current_user.id)
        .order_by(SymptomQuery.created_at.desc())
        .limit(4)
        .all()
    )
    for query in symptoms:
        title = ", ".join(query.symptoms[:3])
        if len(query.symptoms) > 3:
            title += f" +{len(query.symptoms) - 3} more"
        analysis_data = query.analysis_json or {}
        summary_text = analysis_data.get("summary", "Symptom guidance generated")
        recent_items.append(
            HistoryItem(
                id=query.id,
                category="symptom",
                title=title,
                summary=summary_text[:140] + ("..." if len(summary_text) > 140 else ""),
                badge=query.urgency_level.replace("_", " ").title(),
                created_at=query.created_at,
                metadata={"symptom_query_id": query.id, "severity": query.severity},
            )
        )

    recent_items.sort(key=lambda item: item.created_at, reverse=True)

    return DashboardOverviewResponse(
        total_chat_sessions=total_chat_sessions,
        total_chat_messages=total_chat_messages,
        total_reports=total_reports,
        total_symptom_queries=total_symptom_queries,
        recent_activity=recent_items[:6],
        ai_configured=settings.has_valid_gemini_key,
        database_connected=check_db_connection(),
    )
