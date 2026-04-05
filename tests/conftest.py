"""Shared test fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.schemas import NoteRecord

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = PROJECT_ROOT / "mtsamples.csv"


SAMPLE_NOTE_TEXT = (
    "Patient denies chest pain. Started metoprolol 50 mg daily. "
    "History of hypertension. Family history of colon cancer. "
    "Repeat CMP in 3 days. Blood cultures pending."
)


@pytest.fixture
def sample_note() -> NoteRecord:
    """The example note from the spec."""
    return NoteRecord(
        note_id="N001",
        patient_id="P001",
        category="discharge_summary",
        transcript=SAMPLE_NOTE_TEXT,
    )


@pytest.fixture
def csv_path() -> Path:
    return CSV_PATH
