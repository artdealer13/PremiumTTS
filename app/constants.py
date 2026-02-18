"""
Application Constants - Single Source of Truth

This module defines all application-wide constants including:
- Text processing limits
- Audio format specifications
- Synthesis batch configuration
- Voice and language constraints

All validation logic should reference these constants to ensure consistency.
"""

# ============================================================================
# TEXT PROCESSING LIMITS
# ============================================================================

# Maximum text length in characters (Yandex SpeechKit has ~5000 char limit per request)
# We split longer texts into segments automatically
TEXT_MAX_LENGTH = 50_000  # 50K chars ≈ 8-10 pages of text

# Maximum number of language-switch segments in mixed-language mode
# Too many switches can degrade synthesis quality and increase processing time
SEGMENT_LIMIT_MIXED = 100  # Practical limit for smooth processing


# ============================================================================
# AUDIO FORMAT SPECIFICATIONS
# ============================================================================

# Supported audio formats (Yandex SpeechKit compatible)
# - mp3: Most compatible, ~128kbps encoding
# - oggopus: Best quality/size ratio, modern codec
# - lpcm: Uncompressed WAV, highest quality but largest files
VALID_FORMATS = ("mp3", "oggopus", "lpcm")

# Supported sample rates in Hz
# - 48000: Studio quality (recommended for music/premium content)
# - 16000: Telephony quality (sufficient for voice)
# - 8000: Low bandwidth (minimal quality)
VALID_SAMPLE_RATES = ("48000", "16000", "8000")


# ============================================================================
# SYNTHESIS PERFORMANCE
# ============================================================================

# Batch size for parallel synthesis requests
# Larger batches = faster but more memory usage
# Smaller batches = slower but more stable
# Current value balances speed and reliability
SYNTHESIS_BATCH_SIZE = 5  # Process 5 segments concurrently


# ============================================================================
# AUDIO COMBINATION PARAMETERS
# ============================================================================

# Pause duration between audio segments (milliseconds)
# Longer pauses for better pacing in long texts, shorter for quick responses
AUDIO_PAUSE_LONG_MS = 100    # For texts with >10 segments
AUDIO_PAUSE_SHORT_MS = 50     # For texts with ≤10 segments
AUDIO_PAUSE_THRESHOLD = 10    # Segment count threshold for pause selection
