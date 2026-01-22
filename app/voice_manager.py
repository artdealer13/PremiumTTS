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
            'john': 'john', 'lea': 'lea', 'brian': 'brian', 'linda': 'linda',
            'amira': 'amira', 'madirus': 'madirus', 'nick': 'nick', 'madi': 'madi',
            'alyss': 'alyss', 'davis': 'davis', 'jordan': 'jordan', 'marina': 'marina'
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
        """Get only premium voice definitions"""
        return {
            "ru-RU": {
                "premium": [
                    {"id": "oksana", "name": "Оксана", "gender": "female", "description": "Премиальный женский голос высочайшего качества"},
                ]
            },
            "en-US": {
                "premium": [
                    {"id": "amira", "name": "Amira", "gender": "female", "description": "Premium American female voice"},
                    {"id": "madirus", "name": "Madirus", "gender": "male", "description": "Premium expressive male voice"},
                    {"id": "nick", "name": "Nick", "gender": "male", "description": "Premium dynamic male voice"},
                    {"id": "alyss", "name": "Alyss", "gender": "female", "description": "Premium sophisticated female voice"},
                    {"id": "davis", "name": "Davis", "gender": "male", "description": "Premium authoritative male voice"},
                    {"id": "jordan", "name": "Jordan", "gender": "unisex", "description": "Premium versatile voice"},
                    {"id": "marina", "name": "Marina", "gender": "female", "description": "Premium elegant female voice"},
                ]
            }
        }
