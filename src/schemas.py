"""Pydantic models for all pipeline data structures."""

from __future__ import annotations

from pydantic import BaseModel, Field


# --- Input ---

class NoteRecord(BaseModel):
    """A clinical note loaded from the dataset."""
    note_id: str
    patient_id: str
    category: str
    transcript: str
    description: str = ""
    keywords: list[str] = Field(default_factory=list)
    source_specialty: str = ""


# --- Stage 1: Sectioner ---

class Section(BaseModel):
    """A detected section within a clinical note."""
    title: str
    normalized_title: str
    start: int
    end: int
    text: str


# --- Stage 2: Splitter ---

class Statement(BaseModel):
    """A clinical statement split from a section."""
    id: str
    text: str
    section: str  # normalized_title of parent section
    start: int
    end: int


# --- Stage 3: NER ---

class Entity(BaseModel):
    """An extracted clinical entity."""
    id: str
    text: str
    label: str  # condition, symptom, medication, dosage, frequency, lab_test, lab_panel, procedure, follow_up, family_history, temporal
    start: int
    end: int
    section: str
    statement_id: str
    assertion: str = "present"  # filled by assertion stage
    confidence: float = 1.0


# --- Stage 5: Relations ---

class Relation(BaseModel):
    """A relation between two entities."""
    id: str
    source: str  # Entity ID
    target: str  # Entity ID
    relation_type: str  # medication_to_dosage, medication_to_frequency, test_to_pending, test_to_timeframe, condition_to_assertion, family_history_to_condition, followup_to_test
    confidence: float


# --- Stage 6: Evidence ---

class EvidenceItem(BaseModel):
    """A normalized evidence item ready for LLM consumption."""
    trace_id: str
    note_id: str
    section: str
    statement_text: str
    source_text: str
    entity_type: str
    normalized_label: str
    assertion: str
    relation_context: list[str] = Field(default_factory=list)
    confidence: float


# --- Stage 7: LLM Structured Output ---

class ConditionEntry(BaseModel):
    name: str
    source_trace: str

class MedicationEntry(BaseModel):
    name: str
    dosage: str = ""
    source_trace: str

class PendingTestEntry(BaseModel):
    name: str
    source_trace: str

class FollowUpEntry(BaseModel):
    instruction: str
    target_test: str = ""
    source_trace: str

class RecommendedLabEntry(BaseModel):
    name: str
    timeframe: str = ""

class StructuredDischargeOutput(BaseModel):
    """The final structured discharge summary output."""
    note_id: str
    patient_id: str
    document_type: str = "discharge_summary"
    active_conditions: list[ConditionEntry] = Field(default_factory=list)
    historical_conditions: list[ConditionEntry] = Field(default_factory=list)
    negated_conditions: list[ConditionEntry] = Field(default_factory=list)
    family_history: list[ConditionEntry] = Field(default_factory=list)
    medications: list[MedicationEntry] = Field(default_factory=list)
    pending_tests: list[PendingTestEntry] = Field(default_factory=list)
    follow_up_instructions: list[FollowUpEntry] = Field(default_factory=list)
    recommended_labs: list[RecommendedLabEntry] = Field(default_factory=list)
    actionability_flags: list[str] = Field(default_factory=list)
    source_trace: bool = True


# --- Stage 8: Validator ---

class ValidationIssue(BaseModel):
    rule: str
    severity: str  # "error" or "warning"
    message: str
    field: str = ""

class ValidationResult(BaseModel):
    note_id: str
    passed: bool
    issues: list[ValidationIssue] = Field(default_factory=list)


# --- Stage 9: Summarizer ---

class SummaryOutput(BaseModel):
    note_id: str
    mode: str  # provider, patient, operational
    text: str


# --- Pipeline Result ---

class PipelineResult(BaseModel):
    """Complete result from a single note through the pipeline."""
    note_id: str
    structured: StructuredDischargeOutput
    validation: ValidationResult
    summary: SummaryOutput | None = None
    intermediates: dict = Field(default_factory=dict)
