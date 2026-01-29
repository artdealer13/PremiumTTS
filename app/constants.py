"""Константы — лимиты, допустимые значения. Один источник правды."""

# Текст
TEXT_MAX_LENGTH = 50_000
SEGMENT_LIMIT_MIXED = 100

# Форматы и частоты
VALID_FORMATS = ("mp3", "oggopus", "lpcm")
VALID_SAMPLE_RATES = ("48000", "16000", "8000")

# Батч синтеза (при > 10 сегментах)
SYNTHESIS_BATCH_SIZE = 5
