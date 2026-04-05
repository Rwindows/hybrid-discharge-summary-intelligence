"""Stage 2: Clinical statement splitting."""

from __future__ import annotations

import re

from src.schemas import Section, Statement

# Abbreviations that should NOT trigger sentence splits
_ABBREVS = {
    "pt", "dr", "mr", "mrs", "ms", "prof", "hx", "dx", "rx", "sx",
    "ml", "mg", "mcg", "kg", "lb", "oz", "cm", "mm",
    "b.i.d", "t.i.d", "q.i.d", "q.d", "p.o", "p.r.n", "i.v", "i.m",
    "no", "vs", "approx", "appt", "dept", "etc", "hosp",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "oct", "nov", "dec",
}

# Pattern that protects known abbreviations: word.word where left side is an abbrev
_ABBREV_RE = re.compile(
    r"\b(" + "|".join(re.escape(a) for a in sorted(_ABBREVS, key=len, reverse=True)) + r")\.(?=\s)",
    re.IGNORECASE,
)

# Numbered list items: "1.", "2.", etc. at start of text/line
_NUMBERED_LIST_RE = re.compile(r"(?:^|\n)\s*(\d+)\.\s+")

# Split on: sentence-ending period, semicolon, or newline
_SPLIT_RE = re.compile(r"(?<=[.;])\s+|\n+")

# Placeholder to protect abbreviation periods temporarily
_ABBREV_PLACEHOLDER = "\x00ABBREV\x00"


def _protect_abbreviations(text: str) -> str:
    return _ABBREV_RE.sub(lambda m: m.group(1) + _ABBREV_PLACEHOLDER, text)


def _restore_abbreviations(text: str) -> str:
    return text.replace(_ABBREV_PLACEHOLDER, ".")


def _split_text(text: str) -> list[str]:
    """Split text into statements, protecting abbreviations."""
    protected = _protect_abbreviations(text)
    parts = _SPLIT_RE.split(protected)
    return [_restore_abbreviations(p).strip() for p in parts if p.strip()]


def process(transcript: str, sections: list[Section]) -> list[Statement]:
    """Split each section's text into individual clinical statements.

    Returns a flat list of Statement objects with section tags.
    """
    statements: list[Statement] = []
    counter = 0

    for section in sections:
        if not section.text:
            continue

        # Handle numbered list patterns: split on "1.", "2.", etc.
        text = section.text
        numbered = _NUMBERED_LIST_RE.split(text)

        # If numbered list items found, reconstruct chunks
        chunks: list[str] = []
        if len(numbered) > 1:
            # First element is text before the first number (may be empty)
            if numbered[0].strip():
                chunks.append(numbered[0].strip())
            # Subsequent pairs are (number, text)
            i = 1
            while i < len(numbered):
                item_text = numbered[i].strip() if i < len(numbered) else ""
                if item_text:
                    chunks.append(item_text)
                i += 1
        else:
            chunks = [text]

        for chunk in chunks:
            for raw_stmt in _split_text(chunk):
                if len(raw_stmt) < 3:  # skip noise
                    continue
                counter += 1
                stmt_id = f"S{counter:04d}"
                # Approximate character offset within full transcript
                start = transcript.find(raw_stmt)
                end = start + len(raw_stmt) if start >= 0 else -1

                statements.append(
                    Statement(
                        id=stmt_id,
                        text=raw_stmt,
                        section=section.normalized_title,
                        start=max(start, 0),
                        end=max(end, 0),
                    )
                )

    return statements
