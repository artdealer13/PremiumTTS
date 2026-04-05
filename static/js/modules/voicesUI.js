export function ensureValidVoiceSelection(state, voicesByLanguage) {
    const ruVoices = voicesByLanguage["ru-RU"] || [];
    const enVoices = voicesByLanguage["en-US"] || [];
    const currentVoices = voicesByLanguage[state.currentLanguage] || [];

    if (!ruVoices.some((voice) => voice.id === state.selectedVoiceRu)) {
        state.selectedVoiceRu = ruVoices[0]?.id || null;
    }
    if (!enVoices.some((voice) => voice.id === state.selectedVoiceEn)) {
        state.selectedVoiceEn = enVoices[0]?.id || null;
    }
    if (!currentVoices.some((voice) => voice.id === state.selectedVoice)) {
        state.selectedVoice = currentVoices[0]?.id || null;
    }
}

export function renderVoiceSelects(elements, state, voicesByLanguage) {
    const ru = elements.voiceSelectRu;
    const en = elements.voiceSelectEn;
    if (!ru || !en) return;

    const renderOptions = (selectEl, list, selectedId) => {
        if (!selectEl) return;
        if (state.voicesLoading) {
            selectEl.innerHTML = '<option value="">Загрузка...</option>';
            selectEl.disabled = true;
            return;
        }
        if (!list?.length) {
            selectEl.innerHTML = '<option value="">Нет голосов</option>';
            selectEl.disabled = true;
            return;
        }
        selectEl.disabled = false;
        const label = state.voicesFallbackActive
            ? '<option value="" disabled>Голоса по умолчанию (сервер недоступен)</option>'
            : "";

        const withGroups = selectEl.id === "voiceSelectRu";
        const primary = list.filter((v) => !v.backup);
        const backup = list.filter((v) => v.backup);

        const renderOption = (v) => {
            const roleHint = Array.isArray(v.roles) && v.roles.length ? ` · ${v.roles.join("/")}` : "";
            const backupHint = v.backup ? " (запасной)" : "";
            return `<option value="${v.id}">${v.name}${roleHint}${backupHint}</option>`;
        };

        const groupedHtml = withGroups
            ? [
                primary.length
                    ? `<optgroup label="Лучшие голоса">${primary.map(renderOption).join("")}</optgroup>`
                    : "",
                backup.length
                    ? `<optgroup label="Запасной надёжный">${backup.map(renderOption).join("")}</optgroup>`
                    : "",
            ].join("")
            : list.map(renderOption).join("");

        selectEl.innerHTML =
            label +
            groupedHtml;
        const fallbackId = list[0]?.id || "";
        selectEl.value =
            selectedId && list.some((v) => v.id === selectedId) ? selectedId : fallbackId;
    };

    renderOptions(ru, voicesByLanguage["ru-RU"], state.selectedVoiceRu || state.selectedVoice);
    renderOptions(en, voicesByLanguage["en-US"], state.selectedVoiceEn);

    if (elements.headerEnToggle) {
        elements.headerEnToggle.checked = Boolean(state.mixedLanguageUI);
    }
    elements.voiceSelectEnWrap?.classList.toggle("hidden", !state.mixedLanguageUI);
}
