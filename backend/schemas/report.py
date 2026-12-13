from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ReportMetric(BaseModel):
    test_name: str
    value: str
    reference_range: str = "Not specified"
    status: str = "Informational"
    explanation: str


class ReportTerminologyItem(BaseModel):
    term: str
    plain_meaning: str


class ReportAnalysisSummary(BaseModel):
    report_type: str = "General Medical Report"
    overall_summary: str
    key_findings: List[str] = Field(default_factory=list)
    test_values: List[ReportMetric] = Field(default_factory=list)
    terminology_explained: List[ReportTerminologyItem] = Field(default_factory=list)
    questions_for_doctor: List[str] = Field(default_factory=list)


class MedicalReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    page_count: int
    extracted_text_preview: Optional[str] = None
    summary: ReportAnalysisSummary
    disclaimer: str
    created_at: datetime


class MedicalReportListItem(BaseModel):
    id: int
    filename: str
    page_count: int
    report_type: str
    overall_summary: str
    created_at: datetime
