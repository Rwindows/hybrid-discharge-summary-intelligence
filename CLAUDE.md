# Hybrid Discharge Summary Intelligence

## What This Project Does

Converts raw clinical discharge notes into validated structured JSON with actionability flags.
The LLM (GPT-4o-mini) never reads the raw note -- it only receives pre-extracted evidence from deterministic stages.

**Business value:** Identifies patients with high follow-up likelihood (pending tests, unresolved conditions, follow-up instructions) from the note text alone -- no prior patient data needed.

---

## Pipeline Modes

Set via `HDSI_PIPELINE_MODE` in `.env`:

- **`deterministic`** -- Rule-based assembly, no API calls, free, fast. Baseline mode.
- **`hybrid`** -- Same deterministic stages + GPT-4o-mini for final assembly. Handles ambiguity better.

---

## Project Structure

```
src/
  schemas.py          # All Pydantic models -- start here
  sectioner.py        # Stage 1: detect section headings
  splitter.py         # Stage 2: split into clinical statements
  ner.py              # Stage 3: rule-based entity extraction
  assertion.py        # Stage 4: negated / historical / pending / family_history
  relation.py         # Stage 5: medication→dosage, test→pending, etc.
  evidence.py         # Stage 6: flatten to EvidenceItem list (LLM contract)
  llm_structurer.py   # Stage 7: GPT-4o-mini → StructuredDischargeOutput
  validator.py        # Stage 8: 7 deterministic validation rules
  pipeline.py         # Orchestrator -- runs all stages in sequence

config/
  settings.py         # Pydantic Settings, reads from .env with HDSI_ prefix

prompts/
  structurer_system.txt   # LLM system prompt with strict rules + output schema
  structurer_user.txt     # Jinja2 template rendering evidence items

outputs/
  intermediate/{note_id}/   # Per-stage JSON (when save_intermediates=true)
  final/{note_id}.json      # Final StructuredDischargeOutput
  validation/{note_id}_validation.json
```

---

## Quick Start

```bash
# Install dependencies
pip install pydantic pydantic-settings openai jinja2 pandas

# Copy and fill in env
cp .env.example .env
# Edit .env -- add HDSI_OPENAI_API_KEY for hybrid mode

# Run the pipeline (Python)
from src.schemas import NoteRecord
from src.pipeline import Pipeline

note = NoteRecord(
    note_id="N001",
    patient_id="P001",
    category="discharge_summary",
    transcript="Patient denies chest pain. Started metoprolol 50 mg daily. ..."
)

result = Pipeline(mode="deterministic", save_intermediates=True).run(note)
print(result.structured.model_dump_json(indent=2))
print(result.structured.actionability_flags)
```

---

## Configuration (`.env`)

| Variable | Default | Description |
|---|---|---|
| `HDSI_OPENAI_API_KEY` | `` | Required for hybrid mode |
| `HDSI_PIPELINE_MODE` | `deterministic` | `deterministic` or `hybrid` |
| `HDSI_LLM_MODEL` | `gpt-4o-mini` | OpenAI model |
| `HDSI_SAVE_INTERMEDIATES` | `true` | Save per-stage outputs |
| `HDSI_SUMMARY_MODE` | `provider` | `provider`, `patient`, `operational` |

---

## Data Flow

```
Clinical Note (transcript string)
  → sectioner   → list[Section]
  → splitter    → list[Statement]
  → ner         → list[Entity]
  → assertion   → entities + assertion labels (negated/historical/pending/...)
  → relation    → list[Relation]
  → evidence    → list[EvidenceItem]   ← LLM contract boundary
  → [deterministic assembler | GPT-4o-mini]
  → validator   → ValidationResult (7 rules)
  → StructuredDischargeOutput + actionability_flags
```

---

## Actionability Flags

Binary signals on the output that drive ROI:

| Flag | Meaning |
|---|---|
| `pending_test_present` | At least one lab/test marked pending |
| `follow_up_required` | Explicit follow-up instructions found |
| `unresolved_condition_present` | Active condition with no resolution |
| `medication_requires_monitoring` | Medication + pending labs both present |

---

## Key Design Rules

1. **LLM never sees raw text** -- Only processes `EvidenceItem` list from stage 6
2. **Every stage is independently testable** -- `process()` function per module
3. **Deterministic mode is the baseline** -- Hybrid must demonstrably beat it
4. **Post-LLM validation is always enforced** -- 7 hard rules run regardless of mode
5. **No data loader module** -- Pipeline takes transcript strings directly; CSV loading belongs in scripts

---

## Running Tests

```bash
pytest tests/ -v
```
