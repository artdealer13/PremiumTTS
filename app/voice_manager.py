"""Voice management and mapping"""
from typing import Dict, Any

class VoiceManager:
    """Manages voice selection and mapping"""
    
    VOICE_MAP = {
        'ru-RU': {'oksana': 'oksana', 'alena': 'alena', 'filipp': 'filipp', 'jane': 'jane'},
        'en-US': {'john': 'john', 'lea': 'lea', 'brian': 'brian', 'linda': 'linda'}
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
        """Get voice definitions for RU/EN (3–4 best voices per language)"""
        return {
            "ru-RU": {
                "voices": [
                    {"id": "oksana", "name": "Оксана", "gender": "female", "description": "Женский голос высокого качества"},
                    {"id": "alena", "name": "Алена", "gender": "female", "description": "Приятный женский голос"},
                    {"id": "filipp", "name": "Филипп", "gender": "male", "description": "Мужской голос среднего тембра"},
                    {"id": "jane", "name": "Джейн", "gender": "female", "description": "Энергичный женский голос"},
                ]
            },
            "en-US": {
                "voices": [
                    {"id": "john", "name": "John", "gender": "male", "description": "Classic American male voice"},
                    {"id": "lea", "name": "Lea", "gender": "female", "description": "Professional female voice"},
                    {"id": "brian", "name": "Brian", "gender": "male", "description": "Friendly American male voice"},
                    {"id": "linda", "name": "Linda", "gender": "female", "description": "Warm female voice"},
                ]
            },
        }
