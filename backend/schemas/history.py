from datetime import datetime
from typing import Any, Dict, List

from pydantic import BaseModel


class HistoryItem(BaseModel):
    id: int
    category: str  # "chatbot" | "report" | "symptom"
    title: str
    summary: str
    badge: str
    created_at: datetime
    metadata: Dict[str, Any]


class HistoryListResponse(BaseModel):
    total: int
    items: List[HistoryItem]


class DashboardOverviewResponse(BaseModel):
    total_chat_sessions: int
    total_chat_messages: int
    total_reports: int
    total_symptom_queries: int
    recent_activity: List[HistoryItem]
    ai_configured: bool
    database_connected: bool
