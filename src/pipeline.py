"""Pipeline orchestrator: chains all stages for a single note."""

from __future__ import annotations

import json
from pathlib import Path

from src import assertion, evidence, ner, relation, sectioner, splitter, validator
from src.schemas import (
    ConditionEntry,
    EvidenceItem,
    FollowUpEntry,
    MedicationEntry,
    NoteRecord,
    PendingTestEntry,
    PipelineResult,
    RecommendedLabEntry,
    StructuredDischargeOutput,
)


# ---------------------------------------------------------------------------
# Deterministic assembler (builds StructuredDischargeOutput from evidence,
# no LLM required -- this is the baseline mode)
# ---------------------------------------------------------------------------

def _compute_actionability_flags(output: StructuredDischargeOutput) -> list[str]:
    flags = []
    if output.pending_tests:
        flags.append("pending_test_present")
    if output.follow_up_instructions:
        flags.append("follow_up_required")
    if output.active_conditions:
        flags.append("unresolved_condition_present")
    if any(m.dosage for m in output.medications) and output.pending_tests:
        flags.append("medication_requires_monitoring")
    return flags


def _deterministic_assemble(
    note_id: str,
    patient_id: str,
    items: list[EvidenceItem],
) -> StructuredDischargeOutput:
    """Map evidence items directly to output schema fields."""
    active: list[ConditionEntry] = []
    historical: list[ConditionEntry] = []
    negated: list[ConditionEntry] = []
    family: list[ConditionEntry] = []
    medications: list[MedicationEntry] = []
    pending_tests: list[PendingTestEntry] = []
    follow_ups: list[FollowUpEntry] = []
    recommended_labs: list[RecommendedLabEntry] = []

    # Track seen names to avoid duplicates
    seen_active: set[str] = set()
    seen_historical: set[str] = set()
    seen_negated: set[str] = set()
    seen_family: set[str] = set()
    seen_meds: set[str] = set()
    seen_pending: set[str] = set()
    seen_followups: set[str] = set()

    # Build a dosage lookup: med name → dosage string (from relation_context)
    dosage_for_med: dict[str, str] = {}
    for item in items:
        if item.entity_type == "medication":
            for ctx in item.relation_context:
                if ctx.startswith("medication_to_dosage:"):
                    dosage_for_med[item.source_text.lower()] = ctx.split(":", 1)[1].strip()

    for item in items:
        label = item.entity_type
        assertion_val = item.assertion
        name = item.source_text.strip()
        trace = item.statement_text

        if label == "condition":
            if assertion_val == "present":
                key = name.lower()
                if key not in seen_active:
                    seen_active.add(key)
                    active.append(ConditionEntry(name=name, source_trace=trace))
            elif assertion_val == "historical":
                key = name.lower()
                if key not in seen_historical:
                    seen_historical.add(key)
                    historical.append(ConditionEntry(name=name, source_trace=trace))
            elif assertion_val == "negated":
                key = name.lower()
                if key not in seen_negated:
                    seen_negated.add(key)
                    negated.append(ConditionEntry(name=name, source_trace=trace))
            elif assertion_val == "family_history":
                key = name.lower()
                if key not in seen_family:
                    seen_family.add(key)
                    family.append(ConditionEntry(name=name, source_trace=trace))

        elif label == "family_history":
            key = name.lower()
            if key not in seen_family:
                seen_family.add(key)
                family.append(ConditionEntry(name=name, source_trace=trace))

        elif label == "medication":
            key = name.lower()
            if key not in seen_meds:
                seen_meds.add(key)
                dosage = dosage_for_med.get(key, "")
                medications.append(MedicationEntry(name=name, dosage=dosage, source_trace=trace))

        elif label == "lab_test":
            if assertion_val == "pending":
                key = name.lower()
                if key not in seen_pending:
                    seen_pending.add(key)
                    pending_tests.append(PendingTestEntry(name=name, source_trace=trace))
            elif assertion_val == "follow_up_required":
                # Find timeframe from relation_context
                timeframe = ""
                for ctx in item.relation_context:
                    if ctx.startswith("test_to_timeframe:"):
                        timeframe = ctx.split(":", 1)[1].strip()
                key = name.lower()
                if key not in seen_followups:
                    seen_followups.add(key)
                    follow_ups.append(
                        FollowUpEntry(
                            instruction=f"Repeat {name}" + (f" {timeframe}" if timeframe else ""),
                            target_test=name,
                            source_trace=trace,
                        )
                    )
                    recommended_labs.append(RecommendedLabEntry(name=name, timeframe=timeframe))

        elif label == "follow_up":
            # Only add if the statement isn't already covered by a lab_test follow-up
            stmt_key = item.statement_text.lower().strip()
            already_covered = any(
                fu.source_trace.lower().strip() == stmt_key for fu in follow_ups
            )
            if item.statement_text and not already_covered:
                seen_followups.add(item.statement_text)
                follow_ups.append(
                    FollowUpEntry(
                        instruction=item.statement_text,
                        source_trace=item.statement_text,
                    )
                )

    output = StructuredDischargeOutput(
        note_id=note_id,
        patient_id=patient_id,
        active_conditions=active,
        historical_conditions=historical,
        negated_conditions=negated,
        family_history=family,
        medications=medications,
        pending_tests=pending_tests,
        follow_up_instructions=follow_ups,
        recommended_labs=recommended_labs,
    )
    output.actionability_flags = _compute_actionability_flags(output)
    return output


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

class Pipeline:
    def __init__(
        self,
        mode: str = "deterministic",
        save_intermediates: bool = False,
        output_dir: str = "outputs",
    ):
        self.mode = mode
        self.save_intermediates = save_intermediates
        self.output_dir = Path(output_dir)

    def _save(self, note_id: str, stage: str, data: object) -> None:
        if not self.save_intermediates:
            return
        path = self.output_dir / "intermediate" / note_id
        path.mkdir(parents=True, exist_ok=True)
        out_file = path / f"{stage}.json"
        if hasattr(data, "model_dump"):
            payload = data.model_dump()
        elif isinstance(data, list):
            payload = [item.model_dump() if hasattr(item, "model_dump") else item for item in data]
        else:
            payload = data
        out_file.write_text(json.dumps(payload, indent=2))

    def run(self, note: NoteRecord) -> PipelineResult:
        nid = note.note_id

        # Stage 1: Section detection
        sections = sectioner.process(note.transcript)
        self._save(nid, "1_sections", sections)

        # Stage 2: Statement splitting
        statements = splitter.process(note.transcript, sections)
        self._save(nid, "2_statements", statements)

        # Stage 3: NER
        entities = ner.process(statements)
        self._save(nid, "3_entities_raw", entities)

        # Stage 4: Assertion classification
        entities = assertion.process(entities, statements)
        self._save(nid, "4_entities_asserted", entities)

        # Stage 5: Relation extraction
        relations = relation.process(entities, statements)
        self._save(nid, "5_relations", relations)

        # Stage 6: Evidence normalization
        evidence_items = evidence.process(nid, entities, relations, statements)
        self._save(nid, "6_evidence", evidence_items)

        # Stage 7: Structure assembly
        if self.mode == "hybrid":
            from src.llm_structurer import process as llm_process
            structured = llm_process(evidence_items, note)
        else:
            structured = _deterministic_assemble(nid, note.patient_id, evidence_items)
        self._save(nid, "7_structured", structured)

        # Stage 8: Validation
        validation = validator.process(structured)
        self._save(nid, "8_validation", validation)

        # Save final output
        final_path = self.output_dir / "final" / f"{nid}.json"
        final_path.parent.mkdir(parents=True, exist_ok=True)
        final_path.write_text(structured.model_dump_json(indent=2))

        # Save validation report
        val_path = self.output_dir / "validation" / f"{nid}_validation.json"
        val_path.parent.mkdir(parents=True, exist_ok=True)
        val_path.write_text(validation.model_dump_json(indent=2))

        return PipelineResult(
            note_id=nid,
            structured=structured,
            validation=validation,
        )
