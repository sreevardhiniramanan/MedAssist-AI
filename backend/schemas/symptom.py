from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class SymptomRequest(BaseModel):
    symptoms: List[str] = Field(..., min_length=1, max_length=20)
    duration: str = Field(..., min_length=1, max_length=100)
    severity: str = Field(..., pattern="^(mild|moderate|severe)$")
    age_group: Optional[str] = Field(default=None, max_length=60)
    additional_notes: Optional[str] = Field(default=None, max_length=2000)


class SymptomExplanation(BaseModel):
    topic: str
    overview: str
    common_considerations: List[str] = Field(default_factory=list)


class SymptomAnalysisResult(BaseModel):
    summary: str
    urgency_level: str = "routine"  # routine | prompt_care | urgent_emergency
    urgency_guidance: str
    emergency_warning_signs: List[str] = Field(default_factory=list)
    possible_explanations: List[SymptomExplanation] = Field(default_factory=list)
    self_care_and_next_steps: List[str] = Field(default_factory=list)
    when_to_seek_care: str


class SymptomQueryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symptoms: List[str]
    duration: str
    severity: str
    age_group: Optional[str] = None
    additional_notes: Optional[str] = None
    urgency_level: str
    analysis: SymptomAnalysisResult
    disclaimer: str
    created_at: datetime
