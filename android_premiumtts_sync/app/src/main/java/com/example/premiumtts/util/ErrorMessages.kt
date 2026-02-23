package com.example.premiumtts.util

/**
 * Централизованные сообщения об ошибках.
 * Один файл — легче править и переводить.
 */
object ErrorMessages {
    const val AUTH = "Ошибка авторизации. Проверьте API ключи"
    const val FORBIDDEN = "Доступ запрещен. Проверьте права доступа"
    const val RATE_LIMIT = "Превышен лимит запросов. Подождите немного"
    const val NETWORK = "Ошибка сети. Проверьте подключение к интернету"
    const val TIMEOUT = "Сервер не отвечает. Проверьте интернет (Wi‑Fi/мобильные данные) и попробуйте снова"
    const val SERVER = "Ошибка сервера. Попробуйте позже"
    const val IO = "Ошибка ввода-вывода"
    const val EMPTY_AUDIO = "Не удалось получить аудио данные"
    const val ENTER_TEXT = "Введите текст для синтеза"
    const val SELECT_VOICE = "Выберите голос"
    const val FOLDER_NOT_CONFIGURED = "Folder ID не настроен"
    const val TEXT_TOO_LONG = "Текст слишком длинный. Максимум 50 000 символов. Разбейте на части."
    const val UNKNOWN = "Неизвестная ошибка"

    fun synthesis(message: String?): String =
        "Ошибка синтеза: ${message ?: UNKNOWN}"

    fun io(message: String?): String =
        message ?: IO

    fun unknown(throwable: Throwable): String =
        throwable.message ?: throwable.javaClass.simpleName
}
