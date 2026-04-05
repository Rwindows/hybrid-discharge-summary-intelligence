"""Stage 6: Evidence normalization -- bridges deterministic extraction and LLM."""

from __future__ import annotations

import hashlib

from src.schemas import Entity, EvidenceItem, Relation, Statement


def _trace_id(note_id: str, entity_id: str) -> str:
    raw = f"{note_id}:{entity_id}"
    return hashlib.md5(raw.encode()).hexdigest()[:12]


def _build_relation_context(entity: Entity, relations: list[Relation], entity_map: dict[str, Entity]) -> list[str]:
    """Collect texts of entities related to this entity."""
    context = []
    for rel in relations:
        if rel.source == entity.id and rel.target != entity.id:
            target = entity_map.get(rel.target)
            if target:
                context.append(f"{rel.relation_type}: {target.text}")
        elif rel.target == entity.id and rel.source != entity.id:
            source = entity_map.get(rel.source)
            if source:
                context.append(f"{rel.relation_type}: {source.text}")
    return context


def process(
    note_id: str,
    entities: list[Entity],
    relations: list[Relation],
    statements: list[Statement],
) -> list[EvidenceItem]:
    """Produce a flat list of EvidenceItems ready for LLM consumption.

    Each item carries full provenance: source text, section, statement,
    assertion status, and any related entity context.
    """
    stmt_map = {s.id: s for s in statements}
    entity_map = {e.id: e for e in entities}

    # Skip dosage/frequency/temporal/follow_up labels as standalone items --
    # they appear as relation_context on the parent entity instead
    _SKIP_STANDALONE = {"dosage", "frequency", "temporal"}

    items: list[EvidenceItem] = []

    for entity in entities:
        if entity.label in _SKIP_STANDALONE:
            continue

        stmt = stmt_map.get(entity.statement_id)
        stmt_text = stmt.text if stmt else ""

        rel_context = _build_relation_context(entity, relations, entity_map)

        items.append(
            EvidenceItem(
                trace_id=_trace_id(note_id, entity.id),
                note_id=note_id,
                section=entity.section,
                statement_text=stmt_text,
                source_text=entity.text,
                entity_type=entity.label,
                normalized_label=entity.label,
                assertion=entity.assertion,
                relation_context=rel_context,
                confidence=entity.confidence,
            )
        )

    return items
