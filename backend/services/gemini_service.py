import json
import logging
from typing import Any, Dict, List, Optional

from google import genai
from google.genai import types

from backend.core.config import get_settings
from backend.schemas.report import ReportAnalysisSummary
from backend.schemas.symptom import SymptomAnalysisResult

logger = logging.getLogger(__name__)

MEDICAL_DISCLAIMER = (
    "Informational Notice: MedAssist AI provides general healthcare education only. "
    "It does not provide medical diagnosis, clinical advice, or treatment. Always consult "
    "a licensed healthcare professional for medical decisions, and seek emergency care "
    "immediately if you experience severe or life-threatening symptoms."
)


class GeminiUnavailableError(RuntimeError):
    """Raised when Gemini API is not configured or unreachable."""


class GeminiResponseError(RuntimeError):
    """Raised when Gemini returns an invalid or blocked response."""


class GeminiService:
    """Wrapper around Google Gemini API for healthcare information tasks."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def _get_client(self) -> genai.Client:
        if not self.settings.has_valid_gemini_key:
            raise GeminiUnavailableError(
                "Gemini API key is not configured. Add a valid GEMINI_API_KEY in your .env file and restart the server."
            )
        return genai.Client(api_key=self.settings.GEMINI_API_KEY.strip())

    def _handle_api_exception(self, exc: Exception) -> None:
        logger.exception("Gemini API call failed: %s", exc)
        message = str(exc)
        lowered = message.lower()
        if "api_key" in lowered or "api key" in lowered or "permission_denied" in lowered or "401" in lowered or "403" in lowered:
            raise GeminiUnavailableError(
                "Gemini API authentication failed. Please verify your GEMINI_API_KEY in .env."
            ) from exc
        if "quota" in lowered or "429" in lowered or "resource_exhausted" in lowered:
            raise GeminiUnavailableError(
                "Gemini API rate limit or quota exceeded. Please try again shortly."
            ) from exc
        raise GeminiUnavailableError(
            f"Gemini AI service is currently unavailable: {message}"
        ) from exc

    def generate_chat_reply(
        self,
        conversation_history: List[Dict[str, str]],
        user_message: str,
    ) -> str:
        """Generate an educational healthcare chatbot reply."""
        client = self._get_client()

        system_instruction = (
            "You are MedAssist AI, a helpful, empathetic, and clear healthcare information assistant. "
            "Your role is strictly informational and educational:\n"
            "1. Explain health concepts, preventive care, tests, and wellness topics in plain, accessible language.\n"
            "2. NEVER claim to diagnose conditions, prescribe medications, or replace a licensed doctor.\n"
            "3. When symptoms or urgent issues are mentioned, clearly highlight red-flag warning signs that warrant prompt or emergency medical care.\n"
            "4. Organize longer answers cleanly with short paragraphs or bullet points.\n"
            "5. Keep tone supportive, objective, and easy for patients to understand."
        )

        contents: List[types.Content] = []
        # Include up to the last 12 turns for context
        for item in conversation_history[-12:]:
            role = "user" if item["role"] == "user" else "model"
            contents.append(
                types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=item["content"])],
                )
            )
        contents.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=user_message)],
            )
        )

        try:
            response = client.models.generate_content(
                model=self.settings.GEMINI_MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.4,
                    max_output_tokens=1200,
                ),
            )
        except Exception as exc:
            self._handle_api_exception(exc)

        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise GeminiResponseError("Gemini returned an empty response. Please rephrase your question and try again.")
        return text

    def analyze_medical_report(self, extracted_text: str, filename: str) -> ReportAnalysisSummary:
        """Analyze extracted medical report text into a plain-language structured summary."""
        client = self._get_client()

        # Trim very long reports safely to stay well within token limits
        clipped_text = extracted_text[:28000]

        system_instruction = (
            "You are MedAssist AI, an educational medical report explainer. "
            "Given raw text extracted from a patient's PDF medical report, produce a clear, accurate, "
            "non-diagnostic JSON summary that helps the patient understand medical terms and test values. "
            "Rules:\n"
            "- Explain medical terminology and lab metrics in simple everyday language.\n"
            "- For test_values, extract actual reported values and reference ranges found in the text. "
            "Set status to one of: 'Normal', 'High', 'Low', 'Borderline', or 'Informational' based solely on the report's reference range or wording.\n"
            "- Do NOT invent values that are not in the report.\n"
            "- Do NOT diagnose diseases; instead provide helpful questions the patient can ask their clinician."
        )

        prompt = (
            f"Report Filename: {filename}\n\n"
            f"Extracted Report Text:\n\"\"\"\n{clipped_text}\n\"\"\"\n\n"
            "Return a structured JSON explanation matching the requested schema."
        )

        try:
            response = client.models.generate_content(
                model=self.settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.2,
                    response_mime_type="application/json",
                    response_schema=ReportAnalysisSummary,
                ),
            )
        except Exception as exc:
            self._handle_api_exception(exc)

        raw = (getattr(response, "text", None) or "").strip()
        if not raw:
            raise GeminiResponseError("Gemini returned an empty analysis for this report.")

        try:
            data = json.loads(raw)
            return ReportAnalysisSummary.model_validate(data)
        except Exception as exc:
            logger.exception("Failed to parse structured report JSON: %s | raw=%s", exc, raw[:500])
            raise GeminiResponseError(
                "Could not parse the AI report summary format. Please try again."
            ) from exc

    def analyze_symptoms(
        self,
        symptoms: List[str],
        duration: str,
        severity: str,
        age_group: Optional[str] = None,
        additional_notes: Optional[str] = None,
    ) -> SymptomAnalysisResult:
        """Generate general informational possibilities and care guidance for reported symptoms."""
        client = self._get_client()

        system_instruction = (
            "You are MedAssist AI, a cautious healthcare information assistant. "
            "Given a user's symptoms, duration, severity, and optional context, provide general educational information.\n"
            "Strict Safety Rules:\n"
            "1. NEVER claim to diagnose a disease or state that the user has a specific condition.\n"
            "2. Use phrases like 'Common general considerations include' or 'May be associated with'.\n"
            "3. Set urgency_level to:\n"
            "   - 'urgent_emergency' if any symptom or combination suggests potential emergency warning signs "
            "(e.g., chest pain/pressure, severe shortness of breath, sudden weakness/numbness/slurred speech, "
            "severe bleeding, fainting, anaphylaxis, suicidal ideation, severe abdominal pain, high fever with stiff neck/confusion).\n"
            "   - 'prompt_care' if severity is severe or duration is prolonged/worsening without immediate life-threatening red flags.\n"
            "   - 'routine' for mild/moderate short-duration symptoms without red flags.\n"
            "4. Always list relevant emergency_warning_signs so the user knows when to seek urgent/emergency care immediately.\n"
            "5. Provide practical, safe general next steps and when_to_seek_care guidance."
        )

        details = [
            f"Symptoms: {', '.join(symptoms)}",
            f"Duration: {duration}",
            f"Reported Severity: {severity}",
        ]
        if age_group:
            details.append(f"Age Group: {age_group}")
        if additional_notes:
            details.append(f"Additional Context: {additional_notes}")

        prompt = (
            "Please provide general educational health information for the following symptom report:\n"
            + "\n".join(details)
        )

        try:
            response = client.models.generate_content(
                model=self.settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.3,
                    response_mime_type="application/json",
                    response_schema=SymptomAnalysisResult,
                ),
            )
        except Exception as exc:
            self._handle_api_exception(exc)

        raw = (getattr(response, "text", None) or "").strip()
        if not raw:
            raise GeminiResponseError("Gemini returned an empty symptom analysis.")

        try:
            data = json.loads(raw)
            result = SymptomAnalysisResult.model_validate(data)
            if result.urgency_level not in {"routine", "prompt_care", "urgent_emergency"}:
                result.urgency_level = "prompt_care" if severity == "severe" else "routine"
            return result
        except Exception as exc:
            logger.exception("Failed to parse structured symptom JSON: %s | raw=%s", exc, raw[:500])
            raise GeminiResponseError(
                "Could not parse the AI symptom guidance format. Please try again."
            ) from exc


def get_gemini_service() -> GeminiService:
    return GeminiService()
