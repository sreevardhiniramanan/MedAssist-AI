import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from backend.core.config import get_settings
from backend.database import Base, check_db_connection, engine
from backend.models import ChatMessage, ChatSession, MedicalReport, SymptomQuery, User  # noqa: F401
from backend.routers import auth, chat, dashboard, history, reports, symptoms

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database tables on startup if the database is reachable."""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables verified/created successfully.")
    except Exception as exc:
        logger.warning("Could not initialize database tables on startup: %s", exc)
    yield


settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    description="Intelligent Healthcare Information Assistant MVP (Informational Use Only)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(OperationalError)
async def database_operational_error_handler(request: Request, exc: OperationalError):
    logger.error("PostgreSQL operational error on %s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=503,
        content={
            "detail": (
                "Database connection failed. Ensure PostgreSQL is running, the database exists "
                "(e.g., CREATE DATABASE medassist_db;), and DATABASE_URL in .env has the right password."
            )
        },
    )


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(request: Request, exc: SQLAlchemyError):
    logger.error("Database error on %s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "A database error occurred. Check server logs and PostgreSQL setup."},
    )


@app.get("/api/health", tags=["Health"])
def health_check() -> dict:
    db_ok = check_db_connection()
    return {
        "status": "ok" if db_ok else "degraded",
        "database_connected": db_ok,
        "gemini_configured": settings.has_valid_gemini_key,
        "gemini_model": settings.GEMINI_MODEL,
    }


app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(chat.router)
app.include_router(reports.router)
app.include_router(symptoms.router)
app.include_router(history.router)

if FRONTEND_DIR.exists():
    @app.get("/", include_in_schema=False)
    def serve_root():
        return FileResponse(FRONTEND_DIR / "index.html")

    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
