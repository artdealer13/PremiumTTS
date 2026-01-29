"""Voice management and mapping"""
from typing import Dict, Any, Optional

class VoiceManager:
    """Manages voice selection and mapping"""
    
    VOICE_MAP = {
        'ru-RU': {
            'alena': 'alena', 'filipp': 'filipp', 'ermil': 'ermil', 'jane': 'jane',
            'omazh': 'omazh', 'zahar': 'zahar', 'dasha': 'dasha', 'julia': 'julia',
            'lera': 'lera', 'masha': 'masha', 'marina': 'marina', 'alexander': 'alexander',
            'kirill': 'kirill', 'anton': 'anton', 'oksana': 'oksana',
            'amira': 'amira', 'madi': 'madi'
        },
        'en-US': {
            # Для смешанного режима RU/EN оставляем только проверенные английские голоса
            'john': 'john', 'lea': 'lea',
        }
    }
    
    DEFAULT_VOICES = {
        'ru-RU': 'oksana',
        'en-US': 'john'
    }
    
    def get_voice_for_language(self, voice: str, language: str) -> str:
        """Get appropriate voice for language"""
        if language in self.VOICE_MAP and voice in self.VOICE_MAP[language]:
            return self.VOICE_MAP[language][voice]
        return self.DEFAULT_VOICES.get(language, 'alena' if language == 'ru-RU' else 'john')
    
    def get_voice_definitions(self) -> Dict[str, Any]:
        """Get only premium voice definitions (safe set for RU/EN mixed mode)"""
        return {
            "ru-RU": {
                "premium": [
                    {
                        "id": "oksana",
                        "name": "Оксана",
                        "gender": "female",
                        "description": "Премиальный женский голос высочайшего качества",
                    },
                ]
            },
            "en-US": {
                "premium": [
                    {
                        "id": "john",
                        "name": "John",
                        "gender": "male",
                        "description": "Classic American male voice",
                    },
                    {
                        "id": "lea",
                        "name": "Lea",
                        "gender": "female",
                        "description": "Professional American female voice",
                    },
                ]
            },
        }
