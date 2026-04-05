"""Stage 5: Relation extraction using span-distance heuristics."""

from __future__ import annotations

from src.schemas import Entity, Relation, Statement

_relation_counter = 0


def _next_id() -> str:
    global _relation_counter
    _relation_counter += 1
    return f"R{_relation_counter:04d}"


def reset_counter() -> None:
    global _relation_counter
    _relation_counter = 0


# Max token distance to consider two entities related within a statement
_MAX_TOKEN_DISTANCE = 10


def _token_distance(e1: Entity, e2: Entity) -> int:
    """Approximate token distance between two entities by character span."""
    gap = abs(e1.end - e2.start) if e1.end <= e2.start else abs(e2.end - e1.start)
    # Rough token estimate: 1 token ≈ 5 chars
    return gap // 5


def _by_statement(entities: list[Entity]) -> dict[str, list[Entity]]:
    grouped: dict[str, list[Entity]] = {}
    for e in entities:
        grouped.setdefault(e.statement_id, []).append(e)
    return grouped


def process(entities: list[Entity], statements: list[Statement]) -> list[Relation]:
    """Extract relations between entities using heuristics.

    Supported relation types:
    - medication_to_dosage
    - medication_to_frequency
    - test_to_pending
    - test_to_timeframe
    - condition_to_assertion
    - family_history_to_condition
    - followup_to_test
    """
    reset_counter()
    relations: list[Relation] = []
    by_stmt = _by_statement(entities)

    for stmt_id, stmt_entities in by_stmt.items():
        meds = [e for e in stmt_entities if e.label == "medication"]
        dosages = [e for e in stmt_entities if e.label == "dosage"]
        freqs = [e for e in stmt_entities if e.label == "frequency"]
        labs = [e for e in stmt_entities if e.label in ("lab_test", "lab_panel")]
        conditions = [e for e in stmt_entities if e.label == "condition"]
        family_hist = [e for e in stmt_entities if e.label == "family_history"]
        followups = [e for e in stmt_entities if e.label == "follow_up"]
        temporals = [e for e in stmt_entities if e.label == "temporal"]

        # medication → dosage
        for med in meds:
            for dos in dosages:
                if _token_distance(med, dos) <= _MAX_TOKEN_DISTANCE:
                    relations.append(
                        Relation(
                            id=_next_id(),
                            source=med.id,
                            target=dos.id,
                            relation_type="medication_to_dosage",
                            confidence=0.9,
                        )
                    )

        # medication → frequency
        for med in meds:
            for freq in freqs:
                if _token_distance(med, freq) <= _MAX_TOKEN_DISTANCE:
                    relations.append(
                        Relation(
                            id=_next_id(),
                            source=med.id,
                            target=freq.id,
                            relation_type="medication_to_frequency",
                            confidence=0.85,
                        )
                    )

        # lab_test → pending (assertion on the entity)
        for lab in labs:
            if lab.assertion == "pending":
                relations.append(
                    Relation(
                        id=_next_id(),
                        source=lab.id,
                        target=lab.id,
                        relation_type="test_to_pending",
                        confidence=0.9,
                    )
                )

        # lab_test → timeframe (temporal cue nearby)
        for lab in labs:
            for temp in temporals:
                if _token_distance(lab, temp) <= _MAX_TOKEN_DISTANCE:
                    relations.append(
                        Relation(
                            id=_next_id(),
                            source=lab.id,
                            target=temp.id,
                            relation_type="test_to_timeframe",
                            confidence=0.8,
                        )
                    )

        # family_history entity → condition in same statement
        for fh in family_hist:
            for cond in conditions:
                if _token_distance(fh, cond) <= _MAX_TOKEN_DISTANCE * 2:
                    relations.append(
                        Relation(
                            id=_next_id(),
                            source=fh.id,
                            target=cond.id,
                            relation_type="family_history_to_condition",
                            confidence=0.85,
                        )
                    )

        # followup → lab_test
        for fu in followups:
            for lab in labs:
                if _token_distance(fu, lab) <= _MAX_TOKEN_DISTANCE:
                    relations.append(
                        Relation(
                            id=_next_id(),
                            source=fu.id,
                            target=lab.id,
                            relation_type="followup_to_test",
                            confidence=0.85,
                        )
                    )

    return relations
