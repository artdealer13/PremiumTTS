# -*- coding: utf-8 -*-
"""Golden mixed RU/EN cases loaded from data file.

This suite is intentionally data-driven so non-code contributors can
add/adjust edge-cases in JSON without touching test logic.

Cases with "requires_lingua": true are skipped when lingua-language-detector
is not installed — they test intra-sentence boundary detection which the
regex fallback cannot perform.
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.language_detector import LanguageDetector, LINGUA_AVAILABLE


CASES_PATH = Path(__file__).parent / "data" / "mixed_golden_cases.json"


def _load_cases():
    raw = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    return [
        (item["text"], item["expected_chain"], item.get("note", ""), item.get("requires_lingua", False))
        for item in raw
    ]


@pytest.mark.parametrize("text, expected_chain, note, requires_lingua", _load_cases())
def test_mixed_golden_phrase_chain(text: str, expected_chain: str, note: str, requires_lingua: bool):
    if requires_lingua and not LINGUA_AVAILABLE:
        pytest.skip("lingua-language-detector not installed — intra-sentence boundary detection unavailable")

    detector = LanguageDetector()
    detector.clear_cache()

    segments = detector.detect_segments(text)
    chain = "→".join(segment["language"] for segment in segments)

    assert chain == expected_chain, (
        f"Golden case failed: {note or 'no note'} | text={text!r} "
        f"| got={chain!r} expected={expected_chain!r}"
    )
