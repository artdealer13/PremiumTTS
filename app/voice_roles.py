"""Shared role capabilities for Yandex premium voices."""

from typing import Dict, Set

VOICE_ROLE_CAPABILITIES: Dict[str, Set[str]] = {
    "alena": {"neutral", "good"},
    "marina": {"neutral", "whisper", "friendly"},
    "dasha": {"neutral", "cheerful", "friendly"},
    "kirill": {"neutral", "strict", "cheerful"},
    "alexander": {"neutral", "cheerful"},
    "masha": {"cheerful", "strict", "friendly"},
    "lera": {"neutral", "friendly"},
}


def get_supported_roles(voice: str) -> Set[str]:
    """Return supported role set for a voice, normalized to lowercase."""
    return VOICE_ROLE_CAPABILITIES.get((voice or "").strip().lower(), set())
