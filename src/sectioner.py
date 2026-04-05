"""Stage 1: Section detection for clinical notes."""

from __future__ import annotations

import re

from src.schemas import Section

# Heading normalization map
_HEADING_MAP: dict[str, str] = {
    # Admission / Diagnoses
    "ADMISSION DIAGNOSIS": "admission_diagnoses",
    "ADMISSION DIAGNOSES": "admission_diagnoses",
    "ADMITTING DIAGNOSIS": "admission_diagnoses",
    "ADMITTING DIAGNOSES": "admission_diagnoses",
    "PRINCIPAL DIAGNOSIS": "admission_diagnoses",
    # Discharge
    "DISCHARGE DIAGNOSIS": "discharge_diagnoses",
    "DISCHARGE DIAGNOSES": "discharge_diagnoses",
    "DISCHARGE CONDITION": "discharge_condition",
    "DISCHARGE INSTRUCTIONS": "discharge_instructions",
    "DISCHARGE DISPOSITION": "discharge_disposition",
    "DISCHARGE MEDICATIONS": "discharge_medications",
    "DISCHARGE PLAN": "discharge_plan",
    # History
    "HISTORY OF PRESENT ILLNESS": "history_of_present_illness",
    "HISTORY OF PRESENT ILLNESS (HPI)": "history_of_present_illness",
    "HPI": "history_of_present_illness",
    "CHIEF COMPLAINT": "chief_complaint",
    "CC": "chief_complaint",
    "PAST MEDICAL HISTORY": "past_medical_history",
    "PMH": "past_medical_history",
    "PAST SURGICAL HISTORY": "past_surgical_history",
    "PSH": "past_surgical_history",
    "PAST HISTORY": "past_medical_history",
    "MEDICAL HISTORY": "past_medical_history",
    "SOCIAL HISTORY": "social_history",
    "FAMILY HISTORY": "family_history",
    "REVIEW OF SYSTEMS": "review_of_systems",
    "ROS": "review_of_systems",
    # Medications
    "MEDICATIONS": "medications",
    "CURRENT MEDICATIONS": "medications",
    "HOME MEDICATIONS": "medications",
    "MEDICATIONS ON ADMISSION": "medications",
    "MEDICATIONS ON DISCHARGE": "discharge_medications",
    "ALLERGIES": "allergies",
    # Exam
    "PHYSICAL EXAMINATION": "physical_examination",
    "PHYSICAL EXAM": "physical_examination",
    "EXAM": "physical_examination",
    "VITAL SIGNS": "vital_signs",
    "VITALS": "vital_signs",
    "GENERAL": "general",
    "HEENT": "heent",
    "NECK": "neck",
    "CHEST": "chest",
    "LUNGS": "lungs",
    "CARDIOVASCULAR": "cardiovascular",
    "HEART": "cardiovascular",
    "ABDOMEN": "abdomen",
    "EXTREMITIES": "extremities",
    "NEUROLOGICAL": "neurological",
    "NEURO": "neurological",
    "SKIN": "skin",
    # Labs / Results
    "LABORATORY": "laboratory",
    "LABORATORY DATA": "laboratory",
    "LABORATORY RESULTS": "laboratory",
    "LABS": "laboratory",
    "LAB DATA": "laboratory",
    "DIAGNOSTIC DATA": "diagnostic_data",
    "DIAGNOSTIC RESULTS": "diagnostic_data",
    "IMAGING": "imaging",
    "RADIOLOGY": "imaging",
    # Assessment / Plan
    "ASSESSMENT": "assessment",
    "IMPRESSION": "assessment",
    "ASSESSMENT AND PLAN": "assessment_and_plan",
    "PLAN": "plan",
    "HOSPITAL COURSE": "hospital_course",
    "SUMMARY": "summary",
    "PROBLEM LIST": "problem_list",
    # Follow-up
    "FOLLOW UP": "follow_up",
    "FOLLOW-UP": "follow_up",
    "FOLLOWUP": "follow_up",
    "FOLLOW UP INSTRUCTIONS": "follow_up",
    # Procedures
    "PROCEDURES": "procedures",
    "OPERATIONS": "procedures",
    "PROCEDURE": "procedures",
    # Other
    "SUBJECTIVE": "subjective",
    "OBJECTIVE": "objective",
    "CONDITION ON DISCHARGE": "discharge_condition",
    "RECOMMENDATIONS": "recommendations",
}

# Regex: heading at start of line or after newline
# Matches patterns like "MEDICATIONS:", "HISTORY OF PRESENT ILLNESS:", "HPI:"
_HEADING_RE = re.compile(
    r"^[ \t]*([A-Z][A-Z0-9 /\-()]{1,60}?)[ \t]*:[ \t]*$",
    re.MULTILINE,
)


def _normalize_heading(raw: str) -> str:
    """Return normalized heading key, or slugified raw if not in map."""
    key = raw.strip().upper()
    if key in _HEADING_MAP:
        return _HEADING_MAP[key]
    return re.sub(r"[^a-z0-9]+", "_", key.lower()).strip("_")


def process(transcript: str) -> list[Section]:
    """Detect sections in a clinical note transcript.

    Returns a list of Section objects ordered by position.
    If no headings are found, the entire transcript is returned as a single
    'note' section.
    """
    matches = list(_HEADING_RE.finditer(transcript))

    if not matches:
        return [
            Section(
                title="NOTE",
                normalized_title="note",
                start=0,
                end=len(transcript),
                text=transcript.strip(),
            )
        ]

    sections: list[Section] = []

    for i, match in enumerate(matches):
        heading_raw = match.group(1).strip()
        section_start = match.end()
        section_end = matches[i + 1].start() if i + 1 < len(matches) else len(transcript)

        text = transcript[section_start:section_end].strip()

        sections.append(
            Section(
                title=heading_raw,
                normalized_title=_normalize_heading(heading_raw),
                start=section_start,
                end=section_end,
                text=text,
            )
        )

    return sections
