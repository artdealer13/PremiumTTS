/**
 * Sprint P4.2 — actionable recovery для ошибок синтеза
 */

export function createSynthesisErrorHandler(app) {
    return function onSynthesisError(error, { isAbort } = {}) {
        if (isAbort || error?.name === "AbortError") {
            app.notify?.show("Синтез отменён. Текст сохранён — можно запустить снова.", "warning", {
                actionLabel: "Запустить снова",
                onAction: () => document.getElementById("ttsForm")?.requestSubmit(),
            });
            return;
        }

        const msg = String(error?.message || error || "");
        const status = error?.status ?? 0;

        if (msg.includes("Failed to fetch") || msg.includes("NetworkError")) {
            app.notify?.show("Нет подключения к серверу.", "error", {
                actionLabel: "Попробовать снова",
                onAction: () => document.getElementById("ttsForm")?.requestSubmit(),
            });
            return;
        }

        if (status === 429) {
            app.notify?.show("Слишком много запросов. Подождите ~15 с.", "warning");
            return;
        }

        if (status >= 500) {
            app.notify?.show("Ошибка на сервере. Повторите через минуту.", "error", {
                actionLabel: "Повторить",
                onAction: () => document.getElementById("ttsForm")?.requestSubmit(),
            });
            return;
        }

        if (status === 400) {
            app.notify?.show(msg || "Проверьте текст и настройки.", "error");
            return;
        }

        app.notify?.show(`❌ ${msg}`, "error", {
            actionLabel: "Повторить",
            onAction: () => document.getElementById("ttsForm")?.requestSubmit(),
        });
    };
}
