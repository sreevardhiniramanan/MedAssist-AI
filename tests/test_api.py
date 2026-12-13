import io
from typing import List, Optional

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app
from backend.schemas.report import ReportAnalysisSummary, ReportMetric, ReportTerminologyItem
from backend.schemas.symptom import SymptomAnalysisResult, SymptomExplanation
from backend.services.gemini_service import GeminiUnavailableError, get_gemini_service


SQLALCHEMY_TEST_URL = "sqlite:///./test_medassist.db"
test_engine = create_engine(SQLALCHEMY_TEST_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


class StubGeminiService:
    """Deterministic stub for testing REST routes without hitting external Gemini servers."""

    def generate_chat_reply(self, conversation_history, user_message: str) -> str:
        return f"Educational overview regarding: {user_message}. Consult a licensed clinician for personal care."

    def analyze_medical_report(self, extracted_text: str, filename: str) -> ReportAnalysisSummary:
        assert len(extracted_text) > 20
        return ReportAnalysisSummary(
            report_type="Complete Blood Count (CBC)",
            overall_summary="Sample report summary explaining values in plain language.",
            key_findings=["Hemoglobin is within the typical adult reference range."],
            test_values=[
                ReportMetric(
                    test_name="Hemoglobin",
                    value="14.2 g/dL",
                    reference_range="13.5 - 17.5 g/dL",
                    status="Normal",
                    explanation="Protein in red blood cells that carries oxygen throughout the body.",
                )
            ],
            terminology_explained=[
                ReportTerminologyItem(
                    term="Hemoglobin",
                    plain_meaning="An iron-rich protein in red blood cells that transports oxygen.",
                )
            ],
            questions_for_doctor=["Are any follow-up blood tests needed next year?"],
        )

    def analyze_symptoms(
        self,
        symptoms: List[str],
        duration: str,
        severity: str,
        age_group: Optional[str] = None,
        additional_notes: Optional[str] = None,
    ) -> SymptomAnalysisResult:
        urgency = "urgent_emergency" if "chest pain" in " ".join(symptoms).lower() else "routine"
        return SymptomAnalysisResult(
            summary="General non-diagnostic educational overview for the reported symptoms.",
            urgency_level=urgency,
            urgency_guidance="Seek emergency care immediately for severe red-flag symptoms; otherwise monitor and consult a doctor.",
            emergency_warning_signs=["Chest pain or pressure", "Shortness of breath", "Confusion or fainting"],
            possible_explanations=[
                SymptomExplanation(
                    topic="Common viral or tension-related factors",
                    overview="Mild short-term symptoms often have everyday self-limiting causes, though evaluation helps confirm.",
                    common_considerations=["Rest and hydration", "Monitoring temperature changes"],
                )
            ],
            self_care_and_next_steps=["Stay hydrated", "Track symptom progression"],
            when_to_seek_care="Contact a healthcare provider if symptoms worsen or persist beyond several days.",
        )


class UnavailableGeminiService:
    """Simulates missing/unavailable Gemini API key."""

    def generate_chat_reply(self, *args, **kwargs):
        raise GeminiUnavailableError("Gemini API key is not configured.")

    def analyze_medical_report(self, *args, **kwargs):
        raise GeminiUnavailableError("Gemini API key is not configured.")

    def analyze_symptoms(self, *args, **kwargs):
        raise GeminiUnavailableError("Gemini API key is not configured.")


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_test_db():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_gemini_service] = lambda: StubGeminiService()
    yield
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


def _create_sample_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _auth_headers(client: TestClient) -> dict:
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Student",
            "email": "student@example.com",
            "password": "Password123",
        },
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_static_pages():
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    assert "gemini_configured" in res.json()

    for route in [
        "/",
        "/index.html",
        "/dashboard.html",
        "/chatbot.html",
        "/report.html",
        "/symptoms.html",
        "/history.html",
        "/css/styles.css",
        "/js/api.js",
    ]:
        page = client.get(route)
        assert page.status_code == 200, f"Failed route {route}"


def test_auth_flow():
    client = TestClient(app)
    # Unauthorized check
    assert client.get("/api/auth/me").status_code == 401

    # Register
    reg = client.post(
        "/api/auth/register",
        json={"full_name": "Jane Doe", "email": "jane@example.com", "password": "Password123"},
    )
    assert reg.status_code == 201
    assert reg.json()["user"]["email"] == "jane@example.com"

    # Duplicate email conflict
    dup = client.post(
        "/api/auth/register",
        json={"full_name": "Jane Doe", "email": "jane@example.com", "password": "Password123"},
    )
    assert dup.status_code == 409

    # Login
    login = client.post(
        "/api/auth/login",
        json={"email": "jane@example.com", "password": "Password123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    # Me & Demo & Logout
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["full_name"] == "Jane Doe"

    demo = client.post("/api/auth/demo")
    assert demo.status_code == 200
    assert demo.json()["user"]["is_demo"] is True

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200


def test_all_four_modules_and_dashboard_end_to_end():
    client = TestClient(app)
    headers = _auth_headers(client)

    # 1. Chatbot
    chat_res = client.post(
        "/api/chat/message",
        headers=headers,
        json={"message": "What is HbA1c?"},
    )
    assert chat_res.status_code == 200
    chat_data = chat_res.json()
    session_id = chat_data["session_id"]
    assert "Educational overview" in chat_data["assistant_message"]["content"]

    sessions_res = client.get("/api/chat/sessions", headers=headers)
    assert sessions_res.status_code == 200
    assert len(sessions_res.json()) == 1

    session_detail = client.get(f"/api/chat/sessions/{session_id}", headers=headers)
    assert session_detail.status_code == 200
    assert len(session_detail.json()["messages"]) == 2

    # 2. Medical Report Analyzer (real PyMuPDF extraction)
    pdf_bytes = _create_sample_pdf_bytes(
        "Patient Lab Report\nHemoglobin: 14.2 g/dL (Ref: 13.5 - 17.5 g/dL)\nWBC: 6.4 x10^3/uL"
    )
    report_res = client.post(
        "/api/reports/analyze",
        headers=headers,
        files={"file": ("cbc_panel.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert report_res.status_code == 201
    report_data = report_res.json()
    report_id = report_data["id"]
    assert report_data["page_count"] == 1
    assert report_data["summary"]["report_type"] == "Complete Blood Count (CBC)"

    # Invalid file rejection
    bad_file = client.post(
        "/api/reports/analyze",
        headers=headers,
        files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")},
    )
    assert bad_file.status_code == 422

    resume_pdf = _create_sample_pdf_bytes(
        "John Smith Resume\nProfessional Summary\nWork Experience: Software Engineer\n"
        "Education: Bachelor of Science\nSkills: Python, SQL, Healthcare Software"
    )
    resume_res = client.post(
        "/api/reports/analyze",
        headers=headers,
        files={"file": ("resume.pdf", io.BytesIO(resume_pdf), "application/pdf")},
    )
    assert resume_res.status_code == 422
    assert "resume" in resume_res.json()["detail"].lower()

    invoice_pdf = _create_sample_pdf_bytes(
        "Invoice 1042\nBilling period: January\nAmount due: $500\nPayment terms: Net 30"
    )
    invoice_res = client.post(
        "/api/reports/analyze",
        headers=headers,
        files={"file": ("invoice.pdf", io.BytesIO(invoice_pdf), "application/pdf")},
    )
    assert invoice_res.status_code == 422
    assert "medical report" in invoice_res.json()["detail"].lower()

    # List & get report
    assert len(client.get("/api/reports", headers=headers).json()) == 1
    assert client.get(f"/api/reports/{report_id}", headers=headers).status_code == 200

    # 3. Symptom Assistant
    symptom_res = client.post(
        "/api/symptoms/analyze",
        headers=headers,
        json={
            "symptoms": ["Headache", "Mild fever"],
            "duration": "1 to 3 days",
            "severity": "mild",
            "age_group": "Young Adult (18-35)",
            "additional_notes": "Started after poor sleep",
        },
    )
    assert symptom_res.status_code == 201
    symptom_data = symptom_res.json()
    symptom_id = symptom_data["id"]
    assert symptom_data["urgency_level"] == "routine"
    assert len(symptom_data["analysis"]["emergency_warning_signs"]) >= 1

    # Invalid severity rejected
    bad_symptom = client.post(
        "/api/symptoms/analyze",
        headers=headers,
        json={"symptoms": ["Fever"], "duration": "1 day", "severity": "extreme"},
    )
    assert bad_symptom.status_code == 422

    # 4. User History & Dashboard Overview
    overview = client.get("/api/dashboard/overview", headers=headers)
    assert overview.status_code == 200
    ov = overview.json()
    assert ov["total_chat_sessions"] == 1
    assert ov["total_reports"] == 1
    assert ov["total_symptom_queries"] == 1
    assert ov["total_chat_messages"] == 2

    hist_all = client.get("/api/history", headers=headers)
    assert hist_all.status_code == 200
    assert hist_all.json()["total"] == 3

    hist_report = client.get("/api/history?category=report&search=cbc", headers=headers)
    assert hist_report.status_code == 200
    assert hist_report.json()["total"] == 1

    assert client.get(f"/api/history/chatbot/{session_id}", headers=headers).status_code == 200
    assert client.get(f"/api/history/report/{report_id}", headers=headers).status_code == 200
    assert client.get(f"/api/history/symptom/{symptom_id}", headers=headers).status_code == 200

    # Cleanup deletes
    assert client.delete(f"/api/chat/sessions/{session_id}", headers=headers).status_code == 204
    assert client.delete(f"/api/reports/{report_id}", headers=headers).status_code == 204
    assert client.delete(f"/api/symptoms/{symptom_id}", headers=headers).status_code == 204


def test_gemini_unavailable_returns_clear_503_error():
    client = TestClient(app)
    headers = _auth_headers(client)
    app.dependency_overrides[get_gemini_service] = lambda: UnavailableGeminiService()

    chat_err = client.post("/api/chat/message", headers=headers, json={"message": "Hello"})
    assert chat_err.status_code == 503
    assert "Gemini API key" in chat_err.json()["detail"]

    pdf_bytes = _create_sample_pdf_bytes("Glucose fasting: 95 mg/dL reference 70-99 mg/dL")
    rep_err = client.post(
        "/api/reports/analyze",
        headers=headers,
        files={"file": ("glucose.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert rep_err.status_code == 503

    sym_err = client.post(
        "/api/symptoms/analyze",
        headers=headers,
        json={"symptoms": ["Cough"], "duration": "1 to 3 days", "severity": "mild"},
    )
    assert sym_err.status_code == 503
