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
            "masha": "masha",
            "lera": "lera",
            "jane": "jane",
            "filipp": "filipp",
            "ermil": "ermil",
            "zahar": "zahar",
            "oksana": "oksana",
        },
        # Yandex SpeechKit v1 currently supports only john for en-US.
        "en-US": {"john": "john"},
    }

    DEFAULT_VOICES = {"ru-RU": "alena", "en-US": "john"}

    def get_voice_for_language(
        self,
        voice: str,
        language: str,
        *,
        strict_unknown: bool = False,
    ) -> str:
        """Get appropriate voice for language"""
        if language in self.VOICE_MAP and voice in self.VOICE_MAP[language]:
            return self.VOICE_MAP[language][voice]

        if strict_unknown:
            logger.warning(f"Unknown voice '{voice}' for language '{language}'")
            raise ValidationError(f"Unknown voice {voice} for language {language}")

        return self.DEFAULT_VOICES.get(language, "jane" if language == "ru-RU" else "john")

    def get_voice_definitions(self) -> Dict[str, Any]:
        """Get voice definitions for RU/EN with best-by-default voice list."""
        return {
            "ru-RU": {
                "voices": [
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
                        "id": "marina",
                        "name": "Марина",
                        "gender": "female",
                        "tier": "premium",
                        "roles": ["neutral", "whisper", "friendly"],
                        "backup": False,
                        "description": "Нейросетевой голос с мягкой подачей",
                    },
                    {
                        "id": "filipp",
                        "name": "Филипп",
                        "gender": "male",
                        "tier": "standard",
                        "roles": [],
                        "backup": True,
                        "description": "Запасной надёжный голос (legacy совместимость)",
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
