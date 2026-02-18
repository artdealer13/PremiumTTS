"""Типизированные исключения — без разбора строк, чёткая маршрутизация ошибок."""


class TTSAppError(Exception):
    """Базовое исключение приложения."""
    http_status: int = 500
    user_message: str = "Внутренняя ошибка приложения."


class ValidationError(TTSAppError):
    """Ошибка валидации входных данных."""
    http_status = 400

    def __init__(self, message: str = "Ошибка валидации"):
        super().__init__(message)
        self.user_message = message


class YandexAuthError(TTSAppError):
    """401 / PermissionDenied от Yandex."""
    http_status = 401
    user_message = (
        "Yandex вернул 401/PermissionDenied. "
        "Проверьте folder_id и роли сервисного аккаунта (SpeechKit TTS) в этом folder. "
        "Подробно: YANDEX_SETUP.md"
    )


class YandexRateLimitError(TTSAppError):
    """429 / Too Many Requests - превышен лимит запросов."""
    http_status = 429
    user_message = (
        "Превышен лимит запросов к Yandex API (429 Too Many Requests). "
        "Подождите 1-2 минуты перед следующей попыткой."
    )


class YandexQuotaExceededError(TTSAppError):
    """403 / Quota Exceeded - превышена квота API."""
    http_status = 403
    user_message = (
        "Превышена квота Yandex SpeechKit API. "
        "Проверьте лимиты и биллинг в консоли Yandex Cloud."
    )


class YandexServerError(TTSAppError):
    """500-599 / Server Error - временная проблема на стороне Yandex."""
    http_status = 502

    def __init__(self, status_code: int = 500, message: str = ""):
        super().__init__(message)
        self.user_message = (
            f"Ошибка сервера Yandex API ({status_code}). "
            "Это временная проблема, повторите попытку через несколько минут."
        )


class YandexAPIError(TTSAppError):
    """Общая ошибка TTS API Yandex (если не подходит ни одна из специфичных)."""
    http_status = 502

    def __init__(self, message: str = "Ошибка Yandex TTS API"):
        super().__init__(message)
        self.user_message = message


class YandexTimeoutError(TTSAppError):
    """Таймаут Yandex API."""
    http_status = 504
    user_message = (
        "Превышено время ожидания ответа от Yandex API. "
        "Попробуйте уменьшить размер текста или повторить запрос."
    )


class YandexNoKeyError(TTSAppError):
    """Отсутствует ключ/конфиг для Yandex."""
    http_status = 503
    user_message = (
        "Нет ключа Yandex. Добавьте service_account_key.json. "
        "Инструкция: YANDEX_KEY_PROMPT.md (скопируй промпт в Yandex GPT / ChatGPT)."
    )


class SynthesisError(TTSAppError):
    """Ошибка синтеза (нет аудио, склейка и т.п.)."""
    http_status = 500

    def __init__(self, message: str = "Ошибка синтеза"):
        super().__init__(message)
        self.user_message = message


class AudioProcessingError(TTSAppError):
    """Ошибка обработки аудио файлов (конкатенация, конвертация и т.п.)."""
    http_status = 500

    def __init__(self, message: str = "Ошибка обработки аудио"):
        super().__init__(message)
        self.user_message = message
