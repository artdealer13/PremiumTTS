"""Voice management and mapping"""

from typing import Dict, Any

from loguru import logger

from .exceptions import ValidationError


class VoiceManager:
    """Manages voice selection and mapping"""

    VOICE_MAP = {
        "ru-RU": {
            "alena": "alena",
            "marina": "marina",
            "dasha": "dasha",
            "kirill": "kirill",
            "alexander": "alexander",
        },
        # Yandex SpeechKit v1 currently supports only john for en-US.
        "en-US": {"john": "john"},
    }

    VOICE_ALIASES = {
        "ru-RU": {
            "oksana": "marina",
            "jane": "marina",
            "alyss": "marina",
            "omazh": "marina",
            "ermil": "alexander",
            "zahar": "alexander",
            "filipp": "alexander",
        },
        "en-US": {
            "jane": "john",
            "alyss": "john",
        },
    }

    DEFAULT_VOICES = {"ru-RU": "marina", "en-US": "john"}

    def get_voice_for_language(
        self,
        voice: str,
        language: str,
        *,
        strict_unknown: bool = False,
    ) -> str:
        """Get appropriate voice for language.

        Resolution chain:
        1. Check VOICE_MAP (canonical voices)
        2. Check VOICE_ALIASES (legacy/alternative names)
        3. Return DEFAULT_VOICES (graceful fallback, never fail)

        This ensures we always return a working voice, implementing graceful degradation.
        """
        if language in self.VOICE_MAP and voice in self.VOICE_MAP[language]:
            return self.VOICE_MAP[language][voice]

        alias_map = self.VOICE_ALIASES.get(language, {})
        if voice in alias_map:
            canonical_voice = alias_map[voice]
            logger.info(
                "Resolved legacy voice '{}' for language '{}' to '{}'",
                voice,
                language,
                canonical_voice,
            )
            return canonical_voice

        if strict_unknown:
            logger.warning(f"Unknown voice '{voice}' for language '{language}'")
            raise ValidationError(f"Unknown voice {voice} for language {language}")

        # Graceful fallback: unknown voice -> default for language
        default_voice = self.DEFAULT_VOICES.get(
            language, "marina" if language == "ru-RU" else "john"
        )
        logger.warning(
            f"Voice '{voice}' unknown for language '{language}', falling back to default voice '{default_voice}'"
        )
        return default_voice

    def get_voice_definitions(self) -> Dict[str, Any]:
        """Get voice definitions for RU/EN with best-by-default voice list."""
        return {
            "ru-RU": {
                "voices": [
                    {
                        "id": "marina",
                        "name": "Марина",
                        "gender": "female",
                        "tier": "premium",
                        "roles": ["friendly", "cheerful", "oratory", "neutral", "whisper"],
                        "backup": False,
                        "description": "Нейросетевой голос с мягкой подачей (default v3)",
                    },
                    {
                        "id": "alena",
                        "name": "Алёна",
                        "gender": "female",
                        "tier": "premium",
                        "roles": ["neutral", "good"],
                        "backup": False,
                        "description": "Нейросетевой голос, универсален для учебных текстов",
                    },
                    {
                        "id": "dasha",
                        "name": "Даша",
                        "gender": "female",
                        "tier": "premium",
                        "roles": ["neutral", "cheerful", "friendly"],
                        "backup": False,
                        "description": "Нейросетевой голос с живой интонацией",
                    },
                    {
                        "id": "kirill",
                        "name": "Кирилл",
                        "gender": "male",
                        "tier": "premium",
                        "roles": ["neutral", "strict", "cheerful"],
                        "backup": False,
                        "description": "Нейросетевой голос для технических текстов",
                    },
                    {
                        "id": "alexander",
                        "name": "Александр",
                        "gender": "male",
                        "tier": "premium",
                        "roles": ["neutral", "oratory"],
                        "backup": False,
                        "description": "Нейросетевой голос для выразительной подачи",
                    },
                ]
            },
            "en-US": {
                "voices": [
                    {
                        "id": "john",
                        "name": "John",
                        "gender": "male",
                        "tier": "standard",
                        "roles": [],
                        "backup": False,
                        "description": "Classic American male voice",
                    },
                ]
            },
        }
