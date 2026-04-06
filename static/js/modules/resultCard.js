export function getResultCardLanguageLabel(state) {
    if (state.mixedLanguagePayload) return "Mixed (RU+EN)";
    return state.currentLanguage === "en-US" ? "English" : "Русский";
}

export function getResultCardVoiceLabel(state) {
    if (state.mixedLanguagePayload) {
        const ru = state.selectedVoiceRu || "—";
        const en = state.selectedVoiceEn || "—";
        return `${ru} + ${en}`;
    }
    return state.selectedVoice || state.selectedVoiceRu || "—";
}

export function updateResultCard(elements, state, { status = "idle", message = "" } = {}) {
    const statusEl = elements.resultCardStatus;
    const dotEl = elements.resultStatusDot;
    const voiceEl = elements.resultCardVoice;
    const langEl = elements.resultCardLanguage;
    const formatEl = elements.resultCardFormat;
    const messageEl = elements.resultCardMessage;
    const statusMap = {
        idle: "Ожидание",
        processing: "Синтез",
        success: "Готово",
        partial: "Частично",
        error: "Ошибка",
    };
    if (!statusEl || !voiceEl || !langEl || !formatEl || !messageEl) return;

    statusEl.classList.remove(
        "synthesis-result-card__status--idle",
        "synthesis-result-card__status--processing",
        "synthesis-result-card__status--success",
        "synthesis-result-card__status--partial",
        "synthesis-result-card__status--error",
    );
    statusEl.classList.add(`synthesis-result-card__status--${status}`);
    statusEl.textContent = statusMap[status] || status;

    if (dotEl) {
        dotEl.classList.remove(
            "synthesis-result-card__dot--idle",
            "synthesis-result-card__dot--processing",
            "synthesis-result-card__dot--success",
            "synthesis-result-card__dot--partial",
            "synthesis-result-card__dot--error",
        );
        dotEl.classList.add(`synthesis-result-card__dot--${status}`);
    }

    voiceEl.textContent = getResultCardVoiceLabel(state);
    langEl.textContent = getResultCardLanguageLabel(state);
    formatEl.textContent = (elements.format?.value || "mp3").toUpperCase();
    messageEl.textContent = message || "Ожидание синтеза";
}
