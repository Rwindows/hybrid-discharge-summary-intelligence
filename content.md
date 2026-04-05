# Build Instructions for Copilot

Build a Python research prototype for a hybrid multi-stage NLP pipeline that converts discharge-summary-style clinical narratives into validated structured JSON.

## Goal

Create a hybrid system with:
- deterministic extraction and validation
- LLM-based schema structuring
- optional validated summary generation

The LLM should not process raw note text directly as the only source.
The LLM should receive extracted evidence from earlier stages.

---

## Required Modules

Create these modules:

- sectioner.py
- splitter.py
- ner.py
- assertion.py
- relation.py
- evidence.py
- llm_structurer.py
- validator.py
- summarizer.py
- evaluator.py
- pipeline.py
- schemas.py

---

## Input Format

Read CSV input with columns:
- note_id
- patient_id
- category
- transcript

Optional gold columns:
- gold_sections
- gold_entities
- gold_assertions
- gold_relations
- gold_output_json

---

## Stage Requirements

### sectioner.py
Implement section detection for discharge-summary-like notes.

Capabilities:
- detect common section headings
- normalize heading variants
- preserve section text spans

Return:
- list of section objects with title, normalized_title, start, end, text

### splitter.py
Implement clinical statement splitting.

Requirements:
- use spaCy or medspaCy-friendly logic
- preserve abbreviations like Pt., Dr., Hx., mL., mg.
- split on periods, semicolons, line breaks, and list patterns where appropriate

Return:
- list of statements with original text and section source

### ner.py
Implement extraction for:
- conditions
- symptoms
- medications
- dosage
- frequency
- lab tests
- lab panels
- procedures
- follow-up terms
- family history terms
- temporal cues

Approach:
- rule-based patterns first
- optional spaCy / scispaCy support

Return:
- entity objects with text, label, start, end, section, statement_id

### assertion.py
Implement assertion/context classification.

Supported labels:
- present
- negated
- historical
- family_history
- uncertain
- resolved
- pending
- follow_up_required

Approach:
- rule-based cue matching first
- add optional ambiguity flag for later LLM use

Return:
- entity objects with assertion and confidence

### relation.py
Implement relation extraction.

Supported relations:
- medication_to_dosage
- medication_to_frequency
- test_to_pending
- test_to_timeframe
- condition_to_assertion
- family_history_to_condition
- followup_to_test

Approach:
- deterministic heuristics based on span distance and statement boundaries

Return:
- relation objects with source, target, relation_type, confidence

### evidence.py
Create a normalized evidence layer.

Each evidence item should include:
- note_id
- section
- statement_text
- source_text
- entity_type
- normalized_label
- assertion
- relation_context
- confidence
- trace_id

This evidence layer is what gets sent to the LLM.

### llm_structurer.py
Build the LLM schema structuring module.

Requirements:
- take normalized evidence, not raw transcript alone
- enforce strict JSON schema output
- produce a normalized patient discharge summary object

Output schema should include:
- note_id
- patient_id
- document_type
- active_conditions
- historical_conditions
- negated_conditions
- family_history
- medications
- pending_tests
- follow_up_instructions
- recommended_labs
- actionability_flags
- source_trace

Include prompt templates under /prompts.

### validator.py
Implement deterministic post-LLM validation.

Rules:
- negated conditions cannot appear in active_conditions
- family history cannot appear as active patient diagnosis
- historical conditions must be separate
- dosage requires medication linkage
- pending tests cannot be marked completed
- follow-up recommendations must have source_trace
- required fields must exist

Return:
- validation object with passed flag and issues list

### summarizer.py
Generate concise summaries only from validated structured output.

Modes:
- provider_summary
- patient_summary
- operational_summary

Do not summarize directly from raw note text unless explicitly configured.

### evaluator.py
Implement stage-level and end-to-end evaluation.

Metrics:
- section detection accuracy
- splitting precision / recall / F1
- NER precision / recall / F1
- assertion accuracy and per-class F1
- relation precision / recall / F1
- structured field correctness
- exact match where practical
- false clinical assertion count

Add comparison mode:
- deterministic baseline
- hybrid pipeline

---

## Schema Design

Use Pydantic models for:
- Section
- Statement
- Entity
- Relation
- EvidenceItem
- StructuredDischargeOutput
- ValidationResult
- SummaryOutput

---

## Project Rules

1. Keep every stage independently testable
2. Save intermediate outputs to /outputs/intermediate
3. Save final JSON outputs to /outputs/final
4. Save validation reports to /outputs/validation
5. Add pytest unit tests for each module
6. Add example notes and expected outputs
7. Keep code modular and typed
8. Prefer simple deterministic logic before advanced heuristics

---

## Example Input Note

Patient denies chest pain. Started metoprolol 50 mg daily. History of hypertension. Family history of colon cancer. Repeat CMP in 3 days. Blood cultures pending.

---

## Example Expected Structured Output

{
  "note_id": "N001",
  "patient_id": "P001",
  "document_type": "discharge_summary",
  "active_conditions": [],
  "historical_conditions": [
    {
      "name": "hypertension",
      "source_trace": "History of hypertension."
    }
  ],
  "negated_conditions": [
    {
      "name": "chest pain",
      "source_trace": "Patient denies chest pain."
    }
  ],
  "family_history": [
    {
      "name": "colon cancer",
      "source_trace": "Family history of colon cancer."
    }
  ],
  "medications": [
    {
      "name": "metoprolol",
      "dosage": "50 mg daily",
      "source_trace": "Started metoprolol 50 mg daily."
    }
  ],
  "pending_tests": [
    {
      "name": "blood cultures",
      "source_trace": "Blood cultures pending."
    }
  ],
  "follow_up_instructions": [
    {
      "instruction": "Repeat CMP in 3 days",
      "target_test": "CMP",
      "source_trace": "Repeat CMP in 3 days."
    }
  ],
  "recommended_labs": [
    {
      "name": "CMP",
      "timeframe": "3 days"
    }
  ],
  "actionability_flags": [
    "pending_test_present",
    "follow_up_required"
  ],
  "source_trace": true
}

---

## LLM Prompting Guidance

The LLM should:
- receive normalized evidence plus note metadata
- produce strict JSON only
- never invent unsupported conditions or tests
- preserve assertion status
- preserve source traces
- leave empty arrays when evidence is absent

The LLM should not:
- infer a diagnosis from weak evidence
- move family history into active conditions
- turn pending tests into completed tests
- generate medical advice beyond source-supported follow-up

---

## Deliverables

- runnable hybrid pipeline
- deterministic baseline mode
- hybrid mode with LLM structuring
- sample dataset loader
- sample structured outputs
- validation reports
- evaluation scripts
- prompt templates
- tests
- README with setup and usage

---

## Final Purpose

This project should demonstrate that a hybrid multi-stage NLP approach can produce validated structured outputs from discharge-summary-style clinical narratives, while also supporting downstream healthcare and lab workflow innovation.