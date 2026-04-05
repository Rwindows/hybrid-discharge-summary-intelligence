"""Stage 4: Assertion / context classification for entities."""

from __future__ import annotations

import re

from src.schemas import Entity, Statement

# ---------------------------------------------------------------------------
# Cue patterns per assertion type (checked in priority order)
# ---------------------------------------------------------------------------

# Negation: entity is absent / denied
_NEGATION_CUES = re.compile(
    r"\b(?:den(?:ies|y|ied)|no\b|not\b|negative\s+for|without|absence\s+of"
    r"|free\s+of|ruled?\s+out|none|never|non-)\s*\w*",
    re.IGNORECASE,
)

# Historical: entity existed in the past
_HISTORICAL_CUES = re.compile(
    r"\b(?:history\s+of|h(?:x|istory)\.?\s+of|prior\s+(?:history\s+of|to)?|"
    r"previously|in\s+the\s+past|past\s+(?:medical\s+)?history|"
    r"remote\s+history|former|old|chronic|long[-\s]standing)\b",
    re.IGNORECASE,
)

# Family history
_FAMILY_CUES = re.compile(
    r"\b(?:family\s+history\s+of|family\s+hx\s+of|mother|father|sibling|"
    r"brother|sister|son|daughter|parent|grandparent|grandfather|grandmother)\b",
    re.IGNORECASE,
)

# Uncertain
_UNCERTAIN_CUES = re.compile(
    r"\b(?:possible|possibly|probable|probably|likely|unlikely|suspect(?:ed)?|"
    r"r/o|rule\s+out|cannot\s+exclude|concern(?:ing|ed)\s+for|"
    r"differential|may\s+(?:be|have)|might|question(?:able)?)\b",
    re.IGNORECASE,
)

# Resolved
_RESOLVED_CUES = re.compile(
    r"\b(?:resolved|resolving|improved|improving|cleared|better|stable|"
    r"no\s+longer|discontinued|completed)\b",
    re.IGNORECASE,
)

# Pending / ordered
_PENDING_CUES = re.compile(
    r"\b(?:pending|awaiting|ordered|sent\s+(?:out|off)|collected|"
    r"to\s+be\s+(?:done|repeated|checked|obtained))\b",
    re.IGNORECASE,
)

# Follow-up required
_FOLLOWUP_CUES = re.compile(
    r"\b(?:follow[\s\-]?up|repeat|recheck|return|schedule|refer(?:ral)?|outpatient)\b",
    re.IGNORECASE,
)

# Section-based overrides
_HISTORICAL_SECTIONS = {"past_medical_history", "past_surgical_history", "medical_history"}
_FAMILY_SECTIONS = {"family_history"}
_NEGATION_SECTIONS = set()  # no section-level negation override
_FOLLOWUP_SECTIONS = {"follow_up", "discharge_instructions", "discharge_plan", "recommendations"}
_PENDING_SECTIONS: set[str] = set()


def _pre_window(text: str, entity_start: int, entity_end: int, window: int = 60) -> str:
    """Return text within `window` chars before and up to the entity."""
    pre_start = max(0, entity_start - window)
    return text[pre_start:entity_end]


def _post_window(text: str, entity_end: int, window: int = 40) -> str:
    """Return text within `window` chars after the entity."""
    return text[entity_end:entity_end + window]


# Backward-compatible alias used in _classify
def _context_window(text: str, entity_start: int, entity_end: int, window: int = 60) -> str:
    return _pre_window(text, entity_start, entity_end, window)


def _classify(entity: Entity, stmt: Statement) -> str:
    """Return assertion label for an entity given its statement context."""
    section = entity.section
    pre_text = _context_window(stmt.text, entity.start, entity.end)

    # Section-based overrides (highest priority)
    if section in _FAMILY_SECTIONS or entity.label == "family_history":
        return "family_history"

    if section in _HISTORICAL_SECTIONS:
        return "historical"

    if section in _FOLLOWUP_SECTIONS and entity.label in ("lab_test", "follow_up"):
        return "follow_up_required"

    post_text = _post_window(stmt.text, entity.end)

    # Cue-based classification (order matters)
    if _NEGATION_CUES.search(pre_text):
        return "negated"

    if _FAMILY_CUES.search(pre_text):
        return "family_history"

    if _HISTORICAL_CUES.search(pre_text):
        return "historical"

    if _UNCERTAIN_CUES.search(pre_text):
        return "uncertain"

    if _RESOLVED_CUES.search(pre_text):
        return "resolved"

    # Check both pre and post windows for pending/follow-up (e.g. "blood cultures pending")
    if _PENDING_CUES.search(pre_text) or _PENDING_CUES.search(post_text):
        return "pending"

    if (
        _FOLLOWUP_CUES.search(pre_text) or _FOLLOWUP_CUES.search(post_text)
    ) and entity.label in ("lab_test", "procedure", "follow_up"):
        return "follow_up_required"

    return "present"


def _confidence(assertion: str, pre_text: str) -> float:
    """Heuristic confidence score based on cue strength."""
    if assertion == "present":
        return 0.9
    if assertion in ("negated", "family_history", "historical"):
        return 0.85
    if assertion == "pending":
        return 0.88
    if assertion == "follow_up_required":
        return 0.85
    return 0.75


def process(entities: list[Entity], statements: list[Statement]) -> list[Entity]:
    """Classify assertion status for each entity.

    Updates entities in-place (assertion + confidence) and returns them.
    """
    stmt_map = {s.id: s for s in statements}
    updated: list[Entity] = []

    for entity in entities:
        stmt = stmt_map.get(entity.statement_id)
        if stmt is None:
            updated.append(entity)
            continue

        pre_text = _context_window(stmt.text, entity.start, entity.end)
        assertion = _classify(entity, stmt)
        confidence = _confidence(assertion, pre_text)

        updated.append(
            entity.model_copy(update={"assertion": assertion, "confidence": confidence})
        )

    return updated
