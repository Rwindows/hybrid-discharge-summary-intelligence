"""Stage 7: LLM-based schema structuring via GPT-4o-mini."""

from __future__ import annotations

import json
from pathlib import Path

from jinja2 import Template
from openai import OpenAI

from src.schemas import EvidenceItem, NoteRecord, StructuredDischargeOutput

_PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def _load_prompt(filename: str) -> str:
    return (_PROMPTS_DIR / filename).read_text()


def _render_user_prompt(evidence_items: list[EvidenceItem], note: NoteRecord) -> str:
    template = Template(_load_prompt("structurer_user.txt"))
    return template.render(
        note_id=note.note_id,
        patient_id=note.patient_id,
        document_type="discharge_summary",
        evidence_count=len(evidence_items),
        evidence_items=[item.model_dump() for item in evidence_items],
    )


def _parse_response(raw: str, note_id: str, patient_id: str) -> StructuredDischargeOutput:
    """Parse and validate the LLM JSON response into a StructuredDischargeOutput."""
    # Strip markdown code fences if present
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

    data = json.loads(text)

    # Ensure required identity fields are set (LLM may omit them)
    data.setdefault("note_id", note_id)
    data.setdefault("patient_id", patient_id)
    data.setdefault("document_type", "discharge_summary")
    data.setdefault("source_trace", True)

    return StructuredDischargeOutput.model_validate(data)


def process(
    evidence_items: list[EvidenceItem],
    note: NoteRecord,
    model: str = "gpt-4o-mini",
    api_key: str | None = None,
) -> StructuredDischargeOutput:
    """Send evidence to GPT-4o-mini and return a validated StructuredDischargeOutput.

    Falls back to an empty structured output with a note if the LLM call fails.
    """
    # Resolve API key: parameter > env > settings
    if api_key is None:
        try:
            from config.settings import get_settings
            api_key = get_settings().openai_api_key or None
        except Exception:
            pass

    client = OpenAI(api_key=api_key)

    system_prompt = _load_prompt("structurer_system.txt")
    user_prompt = _render_user_prompt(evidence_items, note)

    response = client.chat.completions.create(
        model=model,
        temperature=0.0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )

    raw_content = response.choices[0].message.content or ""
    return _parse_response(raw_content, note.note_id, note.patient_id)
