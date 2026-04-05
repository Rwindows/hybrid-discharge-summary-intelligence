"""Stage 8: Deterministic post-LLM validation."""

from __future__ import annotations

from src.schemas import StructuredDischargeOutput, ValidationIssue, ValidationResult


def _names(entries: list) -> set[str]:
    return {e.name.lower().strip() for e in entries}


def process(output: StructuredDischargeOutput) -> ValidationResult:
    """Apply 7 deterministic validation rules to the structured output.

    Returns a ValidationResult with pass/fail and a list of issues.
    """
    issues: list[ValidationIssue] = []

    active_names = _names(output.active_conditions)
    negated_names = _names(output.negated_conditions)
    historical_names = _names(output.historical_conditions)
    family_names = _names(output.family_history)
    med_names = {m.name.lower().strip() for m in output.medications}

    # Rule 1: negated conditions cannot appear in active_conditions
    overlap = active_names & negated_names
    for name in overlap:
        issues.append(ValidationIssue(
            rule="no_negated_in_active",
            severity="error",
            message=f"'{name}' appears in both active_conditions and negated_conditions",
            field="active_conditions",
        ))

    # Rule 2: family history cannot appear as active patient diagnosis
    overlap = active_names & family_names
    for name in overlap:
        issues.append(ValidationIssue(
            rule="no_family_history_in_active",
            severity="error",
            message=f"'{name}' appears in both active_conditions and family_history",
            field="active_conditions",
        ))

    # Rule 3: historical conditions must not also appear in active_conditions
    overlap = active_names & historical_names
    for name in overlap:
        issues.append(ValidationIssue(
            rule="no_historical_in_active",
            severity="error",
            message=f"'{name}' appears in both active_conditions and historical_conditions",
            field="active_conditions",
        ))

    # Rule 4: dosage requires medication linkage
    for med in output.medications:
        if med.dosage and not med.name.strip():
            issues.append(ValidationIssue(
                rule="dosage_requires_medication",
                severity="error",
                message=f"Dosage '{med.dosage}' has no associated medication name",
                field="medications",
            ))

    # Rule 5: pending tests cannot be marked completed (source_trace check)
    for test in output.pending_tests:
        if "completed" in test.source_trace.lower() or "done" in test.source_trace.lower():
            issues.append(ValidationIssue(
                rule="pending_test_not_completed",
                severity="error",
                message=f"Pending test '{test.name}' source_trace suggests it is completed",
                field="pending_tests",
            ))

    # Rule 6: follow-up instructions must have a source_trace
    for fu in output.follow_up_instructions:
        if not fu.source_trace.strip():
            issues.append(ValidationIssue(
                rule="followup_requires_source_trace",
                severity="error",
                message=f"Follow-up instruction '{fu.instruction}' has no source_trace",
                field="follow_up_instructions",
            ))

    # Rule 7: required fields must be present
    if not output.note_id.strip():
        issues.append(ValidationIssue(
            rule="required_field",
            severity="error",
            message="note_id is empty",
            field="note_id",
        ))
    if not output.patient_id.strip():
        issues.append(ValidationIssue(
            rule="required_field",
            severity="error",
            message="patient_id is empty",
            field="patient_id",
        ))

    passed = not any(i.severity == "error" for i in issues)

    return ValidationResult(
        note_id=output.note_id,
        passed=passed,
        issues=issues,
    )
