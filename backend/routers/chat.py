from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.chat import ChatMessage, ChatSession
from backend.models.user import User
from backend.schemas.chat import (
    ChatMessageResponse,
    ChatReplyResponse,
    ChatRequest,
    ChatSessionDetail,
    ChatSessionSummary,
)
from backend.services.auth_service import get_current_user
from backend.services.gemini_service import (
    MEDICAL_DISCLAIMER,
    GeminiResponseError,
    GeminiService,
    GeminiUnavailableError,
    get_gemini_service,
)

router = APIRouter(prefix="/api/chat", tags=["AI Chatbot"])


def _build_session_title(first_message: str) -> str:
    cleaned = " ".join(first_message.strip().split())
    if len(cleaned) <= 64:
        return cleaned
    return cleaned[:61].rstrip() + "..."


@router.get("/sessions", response_model=List[ChatSessionSummary])
def list_chat_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ChatSessionSummary]:
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
        .all()
    )
    results: List[ChatSessionSummary] = []
    for session in sessions:
        last_msg = session.messages[-1].content if session.messages else ""
        preview = last_msg[:110] + ("..." if len(last_msg) > 110 else "")
        results.append(
            ChatSessionSummary(
                id=session.id,
                title=session.title,
                message_count=len(session.messages),
                last_message_preview=preview,
                created_at=session.created_at,
                updated_at=session.updated_at,
            )
        )
    return results


@router.get("/sessions/{session_id}", response_model=ChatSessionDetail)
def get_chat_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatSessionDetail:
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation session not found.",
        )
    return ChatSessionDetail.model_validate(session)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation session not found.",
        )
    db.delete(session)
    db.commit()


@router.post("/message", response_model=ChatReplyResponse)
def send_chat_message(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    gemini: GeminiService = Depends(get_gemini_service),
) -> ChatReplyResponse:
    user_text = payload.message.strip()
    if not user_text:
        raise HTTPException(
            status_code=422,
            detail="Please enter a healthcare question before sending.",
        )

    session = None
    history_payload = []

    if payload.session_id is not None:
        session = (
            db.query(ChatSession)
            .filter(ChatSession.id == payload.session_id, ChatSession.user_id == current_user.id)
            .first()
        )
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found.",
            )
        history_payload = [
            {"role": msg.role, "content": msg.content} for msg in session.messages
        ]

    try:
        ai_reply = gemini.generate_chat_reply(history_payload, user_text)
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

    if session is None:
        session = ChatSession(
            user_id=current_user.id,
            title=_build_session_title(user_text),
        )
        db.add(session)
        db.flush()

    user_msg = ChatMessage(session_id=session.id, role="user", content=user_text)
    assistant_msg = ChatMessage(session_id=session.id, role="assistant", content=ai_reply)
    db.add(user_msg)
    db.add(assistant_msg)
    db.commit()
    db.refresh(session)
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return ChatReplyResponse(
        session_id=session.id,
        session_title=session.title,
        user_message=ChatMessageResponse.model_validate(user_msg),
        assistant_message=ChatMessageResponse.model_validate(assistant_msg),
        disclaimer=MEDICAL_DISCLAIMER,
    )
