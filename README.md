# MedAssist AI – Intelligent Healthcare Information Assistant

MedAssist AI is a full-stack healthcare information assistant MVP built with **FastAPI**, **PostgreSQL + SQLAlchemy**, **PyMuPDF**, **Google Gemini API**, and a responsive **HTML/CSS/JavaScript** dashboard.

> **Disclaimer:** MedAssist AI is strictly for general informational and educational purposes. It does not diagnose medical conditions, prescribe treatments, or replace professional medical care.

---

## Project Architecture

```text
MedAssist/
├── backend/
│   ├── core/
│   │   ├── config.py          # Environment settings (.env)
│   │   └── security.py        # Password hashing & JWT tokens
│   ├── models/
│   │   ├── user.py            # User accounts
│   │   ├── chat.py            # ChatSession & ChatMessage
│   │   ├── report.py          # MedicalReport analyses
│   │   └── symptom.py         # SymptomQuery logs
│   ├── schemas/               # Pydantic request/response models
│   ├── routers/
│   │   ├── auth.py            # Register, Login, Demo, Me, Logout
│   │   ├── dashboard.py       # Overview stats & recent activity
│   │   ├── chat.py            # Module 1: AI Healthcare Chatbot
│   │   ├── reports.py         # Module 2: Medical Report Analyzer
│   │   ├── symptoms.py        # Module 3: Symptom Information Assistant
│   │   └── history.py         # Module 4: Unified User History
│   ├── services/
│   │   ├── auth_service.py
│   │   ├── gemini_service.py  # Google Gemini API integration
│   │   └── pdf_service.py     # PyMuPDF validation & text extraction
│   ├── database.py            # SQLAlchemy engine & session management
│   └── main.py                # FastAPI app + static frontend serving
├── frontend/
│   ├── index.html             # Sign In / Register / Demo Access
│   ├── dashboard.html         # Dashboard Overview
│   ├── chatbot.html           # Module 1 UI
│   ├── report.html            # Module 2 UI
│   ├── symptoms.html          # Module 3 UI
│   ├── history.html           # Module 4 UI + Record Detail Dialog
│   ├── css/styles.css
│   └── js/
├── tests/
│   └── test_api.py            # Automated API test suite
├── requirements.txt
└── .env.example
```

---

## Setup Instructions

### 1. Create & Activate Python Virtual Environment

On Windows PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Create the PostgreSQL Database

Ensure the PostgreSQL service (`postgresql-x64-17`) is running, then create the `medassist_db` database (using `psql` or pgAdmin):

```sql
CREATE DATABASE medassist_db;
```

### 3. Configure `.env`

Copy `.env.example` to `.env` and fill in your PostgreSQL credentials and Gemini API key:

```powershell
Copy-Item .env.example .env
```

Edit `.env`:

```env
DATABASE_URL=postgresql+psycopg2://postgres:YOUR_POSTGRES_PASSWORD@localhost:5432/medassist_db
GEMINI_API_KEY=YOUR_ACTUAL_GEMINI_API_KEY
GEMINI_MODEL=gemini-3.5-flash-lite
JWT_SECRET_KEY=replace-with-a-long-random-secret
```

Tables (`users`, `chat_sessions`, `chat_messages`, `medical_reports`, `symptom_queries`) are created automatically when FastAPI starts.

### 4. Run the Application

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Open in your browser:
- **App UI:** `http://127.0.0.1:8000`
- **Interactive Swagger API Docs:** `http://127.0.0.1:8000/docs`

---

## API Testing Instructions

### Automated Test Suite (`pytest`)

Run all endpoint tests (with deterministic AI stubbing and isolated test database):

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

### Manual Endpoint Verification (PowerShell)

1. **Check Health:**
   ```powershell
   Invoke-RestMethod http://127.0.0.1:8000/api/health
   ```
2. **Sign In as Demo User & Save Token:**
   ```powershell
   $auth = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/auth/demo
   $headers = @{ Authorization = "Bearer $($auth.access_token)" }
   ```
3. **Test Dashboard Overview:**
   ```powershell
   Invoke-RestMethod -Uri http://127.0.0.1:8000/api/dashboard/overview -Headers $headers
   ```
4. **Test AI Chatbot:**
   ```powershell
   $body = @{ message = "What does HbA1c measure?" } | ConvertTo-Json
   Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/chat/message -Headers $headers -ContentType "application/json" -Body $body
   ```
5. **Test Symptom Assistant:**
   ```powershell
   $sym = @{ symptoms = @("Headache", "Mild fever"); duration = "1 to 3 days"; severity = "mild" } | ConvertTo-Json
   Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/symptoms/analyze -Headers $headers -ContentType "application/json" -Body $sym
   ```
6. **Test Medical Report Analyzer (PDF Upload):**
   Use `/docs` (`POST /api/reports/analyze`) or `report.html` to upload a `.pdf` report.
7. **Test User History:**
   ```powershell
   Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/history?category=all" -Headers $headers
   ```
