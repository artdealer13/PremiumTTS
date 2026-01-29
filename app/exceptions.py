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


class YandexAPIError(TTSAppError):
    """502 / ошибка TTS API Yandex."""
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


class SynthesisError(TTSAppError):
    """Ошибка синтеза (нет аудио, склейка и т.п.)."""
    http_status = 500

    def __init__(self, message: str = "Ошибка синтеза"):
        super().__init__(message)
        self.user_message = message
