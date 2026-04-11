export function collectPreflightWarnings({
    rawText,
    maxLength,
    mixedLanguageUI,
    mixedLanguagePayload,
    selectedVoiceRu,
    selectedVoiceEn,
    isOnline,
    detectMixedLanguageContent,
}) {
    const warnings = [];
    const text = (rawText || "").trim();
    const len = text.length;

    if (!text) return warnings;

    if (len > 5000 && len <= maxLength) {
        warnings.push("Большой текст: возможны задержки синтеза. Для стабильности лучше разбить на блоки.");
    }

    if (isOnline === false) {
        warnings.push("Нет подключения к интернету. Синтез сейчас недоступен.");
    }

    if (len > 0 && detectMixedLanguageContent(text) && !mixedLanguageUI) {
        warnings.push("Обнаружен смешанный RU+EN текст. Рекомендуется включить «Смешанный режим».");
    }

    if (mixedLanguagePayload && (!selectedVoiceRu || !selectedVoiceEn)) {
        warnings.push("Для mixed режима нужно выбрать оба голоса: RU и EN.");
    }

    if (/^---$/m.test(rawText || "")) {
        warnings.push("Найдены разделители '---'. Пакетный режим отключён в упрощённом цикле.");
    }

    return warnings;
}

export function renderPreflightPanel(panel, list, warnings) {
    if (!panel || !list) return;

    if (!warnings.length) {
        panel.classList.add("hidden");
        panel.setAttribute("hidden", "");
        list.innerHTML = "";
        return;
    }

    list.innerHTML = "";
    const fragment = document.createDocumentFragment();
    warnings.forEach((msg) => {
        const item = document.createElement("li");
        item.textContent = msg;
        fragment.appendChild(item);
    });
    list.appendChild(fragment);
    panel.classList.remove("hidden");
    panel.removeAttribute("hidden");
}
