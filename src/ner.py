"""Stage 3: Named entity recognition (rule-based)."""

from __future__ import annotations

import re

from src.schemas import Entity, Statement

_entity_counter = 0


def _next_id() -> str:
    global _entity_counter
    _entity_counter += 1
    return f"E{_entity_counter:04d}"


def reset_counter() -> None:
    global _entity_counter
    _entity_counter = 0


# ---------------------------------------------------------------------------
# Pattern library
# ---------------------------------------------------------------------------

# Dosage: "50 mg", "10 mcg", "500 mL", "0.5 mg/kg"
_DOSAGE_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|mL|L|units?|IU|mEq|mmol)(?:/\w+)?\b",
    re.IGNORECASE,
)

# Frequency
_FREQUENCY_RE = re.compile(
    r"\b(?:once|twice|three\s+times?)\s+(?:daily|a\s+day|per\s+day|weekly|a\s+week)"
    r"|\b(?:daily|nightly|weekly|monthly|hourly|every\s+\d+\s+hours?)"
    r"|\b(?:b\.?i\.?d\.?|t\.?i\.?d\.?|q\.?i\.?d\.?|q\.?d\.?|p\.?r\.?n\.?|q\.?\d+h?)",
    re.IGNORECASE,
)

# Temporal cues
_TEMPORAL_RE = re.compile(
    r"\b(?:in\s+\d+\s+(?:days?|weeks?|months?|hours?))"
    r"|\b(?:after\s+discharge|on\s+admission|at\s+discharge)"
    r"|\b(?:prior\s+to|before|during|following|upon)\s+\w+"
    r"|\b(?:yesterday|today|tomorrow|this\s+morning|last\s+(?:night|week|month))",
    re.IGNORECASE,
)

# Follow-up cues
_FOLLOWUP_RE = re.compile(
    r"\b(?:follow[\s\-]?up|recheck|repeat|return|refer(?:ral)?|schedule|outpatient)\b",
    re.IGNORECASE,
)

# Pending / ordered tests
_PENDING_RE = re.compile(
    r"\b(?:pending|awaiting|ordered|sent\s+(?:out|off)|collected)\b",
    re.IGNORECASE,
)

# Lab tests (common panels and individual tests)
_LAB_TESTS = [
    "CBC", "CMP", "BMP", "BNP", "HbA1c", "Hgb A1c", "A1c",
    "hemoglobin", "hematocrit", "platelets", "platelet", "WBC", "RBC",
    "sodium", "potassium", "chloride", "bicarbonate", "creatinine", "BUN",
    "glucose", "calcium", "magnesium", "phosphorus", "albumin",
    "ALT", "AST", "alkaline phosphatase", "bilirubin", "LFT",
    "TSH", "T4", "T3", "thyroid",
    "INR", "PT", "PTT", "coagulation",
    "troponin", "CK", "CK-MB", "lipase", "amylase",
    "urinalysis", "urine cultures", "urine culture", "blood cultures", "blood culture", "culture",
    "chest x-ray", "CXR", "CT scan", "MRI", "ultrasound", "EKG", "ECG",
    "echo", "echocardiogram",
]
_LAB_RE = re.compile(
    r"\b(" + "|".join(re.escape(t) for t in sorted(_LAB_TESTS, key=len, reverse=True)) + r"s?\b)",
    re.IGNORECASE,
)

# Procedures
_PROCEDURES = [
    "colonoscopy", "endoscopy", "EGD", "bronchoscopy", "biopsy",
    "catheterization", "catheter", "intubation", "extubation",
    "transfusion", "dialysis", "surgery", "operation", "procedure",
    "resection", "repair", "replacement", "insertion", "removal",
    "lumbar puncture", "thoracentesis", "paracentesis",
]
_PROCEDURE_RE = re.compile(
    r"\b(" + "|".join(re.escape(p) for p in sorted(_PROCEDURES, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)

# Common medications (abbreviated but broad)
_MEDICATIONS = [
    "metoprolol", "lisinopril", "atorvastatin", "simvastatin", "rosuvastatin",
    "amlodipine", "losartan", "valsartan", "hydrochlorothiazide", "furosemide",
    "warfarin", "aspirin", "clopidogrel", "heparin", "enoxaparin",
    "metformin", "insulin", "glipizide", "januvia", "sitagliptin",
    "levothyroxine", "synthroid",
    "omeprazole", "pantoprazole", "famotidine", "ranitidine",
    "prednisone", "methylprednisolone", "dexamethasone",
    "amoxicillin", "augmentin", "azithromycin", "ciprofloxacin", "levofloxacin",
    "vancomycin", "piperacillin", "tazobactam", "ceftriaxone", "cefazolin",
    "morphine", "oxycodone", "hydrocodone", "tramadol", "acetaminophen", "ibuprofen",
    "lorazepam", "diazepam", "alprazolam", "zolpidem",
    "sertraline", "fluoxetine", "escitalopram", "citalopram", "venlafaxine",
    "quetiapine", "risperidone", "haloperidol",
    "albuterol", "ipratropium", "tiotropium", "fluticasone", "budesonide",
    "digoxin", "amiodarone", "diltiazem", "verapamil",
    "potassium chloride", "magnesium sulfate", "normal saline", "lactated ringer",
    "colchicine", "allopurinol",
    "gabapentin", "pregabalin", "phenytoin", "levetiracetam",
    "donepezil", "memantine",
]
_MED_RE = re.compile(
    r"\b(" + "|".join(re.escape(m) for m in sorted(_MEDICATIONS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)

# Conditions / diagnoses
_CONDITIONS = [
    "hypertension", "diabetes mellitus", "diabetes", "hyperlipidemia",
    "hypercholesterolemia", "atrial fibrillation", "heart failure",
    "congestive heart failure", "coronary artery disease", "myocardial infarction",
    "COPD", "asthma", "pneumonia", "pulmonary embolism", "deep vein thrombosis",
    "DVT", "stroke", "TIA", "seizure", "epilepsy",
    "chronic kidney disease", "CKD", "acute kidney injury", "AKI",
    "renal failure", "liver disease", "cirrhosis", "hepatitis",
    "hypothyroidism", "hyperthyroidism", "thyroid disease",
    "anemia", "thrombocytopenia", "leukopenia",
    "cancer", "carcinoma", "malignancy", "tumor", "lymphoma", "leukemia",
    "sepsis", "bacteremia", "infection", "cellulitis",
    "chest pain", "shortness of breath", "dyspnea", "nausea", "vomiting",
    "abdominal pain", "fever", "fatigue", "dizziness", "syncope",
    "edema", "ascites", "pleural effusion",
    "osteoarthritis", "rheumatoid arthritis", "gout",
    "depression", "anxiety", "dementia", "Alzheimer",
    "obesity", "malnutrition",
    "colon cancer", "breast cancer", "lung cancer", "prostate cancer",
    "benign prostatic hypertrophy", "BPH",
    "urinary tract infection", "UTI",
    "gastrointestinal bleed", "GI bleed",
    "peptic ulcer", "GERD", "acid reflux",
]
_CONDITION_RE = re.compile(
    r"\b(" + "|".join(re.escape(c) for c in sorted(_CONDITIONS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)

# Family history cue
_FAMILY_HISTORY_RE = re.compile(
    r"\bfamily\s+history\s+of\s+([A-Za-z][A-Za-z\s]{2,30})",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Extraction helpers
# ---------------------------------------------------------------------------

def _extract_pattern(
    text: str,
    pattern: re.Pattern,
    label: str,
    statement: Statement,
    group: int = 0,
) -> list[Entity]:
    entities = []
    for m in pattern.finditer(text):
        span_text = m.group(group)
        if not span_text.strip():
            continue
        entities.append(
            Entity(
                id=_next_id(),
                text=span_text.strip(),
                label=label,
                start=m.start(group),
                end=m.end(group),
                section=statement.section,
                statement_id=statement.id,
            )
        )
    return entities


def process(statements: list[Statement]) -> list[Entity]:
    """Extract clinical entities from a list of statements.

    Returns all entities across all statements.
    """
    reset_counter()
    all_entities: list[Entity] = []

    for stmt in statements:
        text = stmt.text

        # Conditions
        all_entities += _extract_pattern(text, _CONDITION_RE, "condition", stmt, group=1)

        # Medications
        all_entities += _extract_pattern(text, _MED_RE, "medication", stmt, group=1)

        # Dosage
        all_entities += _extract_pattern(text, _DOSAGE_RE, "dosage", stmt)

        # Frequency
        all_entities += _extract_pattern(text, _FREQUENCY_RE, "frequency", stmt)

        # Lab tests
        all_entities += _extract_pattern(text, _LAB_RE, "lab_test", stmt, group=1)

        # Procedures
        all_entities += _extract_pattern(text, _PROCEDURE_RE, "procedure", stmt, group=1)

        # Follow-up terms
        all_entities += _extract_pattern(text, _FOLLOWUP_RE, "follow_up", stmt)

        # Temporal cues
        all_entities += _extract_pattern(text, _TEMPORAL_RE, "temporal", stmt)

        # Family history (special: captures the condition within)
        for m in _FAMILY_HISTORY_RE.finditer(text):
            condition_text = m.group(1).strip().rstrip(".,;")
            all_entities.append(
                Entity(
                    id=_next_id(),
                    text=condition_text,
                    label="family_history",
                    start=m.start(1),
                    end=m.end(1),
                    section=stmt.section,
                    statement_id=stmt.id,
                )
            )

    return all_entities
