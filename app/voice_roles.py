"""Shared role capabilities for Yandex premium voices."""

from typing import Dict, Set

VOICE_ROLE_CAPABILITIES: Dict[str, Set[str]] = {
    "alena": {"neutral", "good"},
    "marina": {"neutral", "whisper", "friendly"},
    "dasha": {"neutral", "cheerful", "friendly"},
    "kirill": {"neutral", "strict", "cheerful"},
    "alexander": {"neutral", "cheerful"},
    "zamira_ru": {"neutral", "cheerful", "friendly", "oratory"},
    "yulduz_ru": {"neutral", "cheerful", "friendly", "oratory"},
    "saule_ru": {"neutral", "friendly", "cheerful", "oratory"},
    "filipp": {"neutral", "friendly", "cheerful", "oratory"},
    "ermil": {"neutral", "friendly", "cheerful", "oratory"},
    "zahar": {"neutral", "friendly", "cheerful", "oratory"},
}


def get_supported_roles(voice: str) -> Set[str]:
    """Return supported role set for a voice, normalized to lowercase."""
    return VOICE_ROLE_CAPABILITIES.get((voice or "").strip().lower(), set())
