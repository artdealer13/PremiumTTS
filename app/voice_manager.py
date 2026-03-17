"""Voice management and mapping"""

from typing import Dict, Any

from loguru import logger

from .exceptions import ValidationError


class VoiceManager:
    """Manages voice selection and mapping"""

    VOICE_MAP = {
        "ru-RU": {
            "jane": "jane",
            "filipp": "filipp",
            "ermil": "ermil",
            "zahar": "zahar",
            "oksana": "oksana",
            "alena": "alena",
        },
        # Yandex SpeechKit v1 currently supports only john for en-US.
        "en-US": {"john": "john"},
    }

    DEFAULT_VOICES = {"ru-RU": "jane", "en-US": "john"}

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
        """Get voice definitions for RU/EN with curated priorities."""
        return {
            "ru-RU": {
                "voices": [
                    {
                        "id": "jane",
                        "name": "Джейн",
                        "gender": "female",
                        "description": "Более живой и выразительный женский голос",
                    },
                    {
                        "id": "filipp",
                        "name": "Филипп",
                        "gender": "male",
                        "description": "Спокойный мужской голос для длинных текстов",
                    },
                    {
                        "id": "ermil",
                        "name": "Ермил",
                        "gender": "male",
                        "description": "Четкая мужская дикция для учебных и деловых текстов",
                    },
                ]
            },
            "en-US": {
                "voices": [
                    {
                        "id": "john",
                        "name": "John",
                        "gender": "male",
                        "description": "Classic American male voice",
                    },
                ]
            },
        }
