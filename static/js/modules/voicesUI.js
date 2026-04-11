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

    const setSingleOption = (selectEl, text) => {
        selectEl.innerHTML = "";
        const option = document.createElement("option");
        option.value = "";
        option.textContent = text;
        selectEl.appendChild(option);
    };

    const buildOption = (voice) => {
        const option = document.createElement("option");
        option.value = voice.id;
        const roleHint = Array.isArray(voice.roles) && voice.roles.length ? ` · ${voice.roles.join("/")}` : "";
        const backupHint = voice.backup ? " (запасной)" : "";
        option.textContent = `${voice.name}${roleHint}${backupHint}`;
        return option;
    };

    const renderOptions = (selectEl, list, selectedId) => {
        if (!selectEl) return;
        if (state.voicesLoading) {
            setSingleOption(selectEl, "Загрузка...");
            selectEl.disabled = true;
            return;
        }
        if (!list?.length) {
            setSingleOption(selectEl, "Нет голосов");
            selectEl.disabled = true;
            return;
        }
        selectEl.disabled = false;
        selectEl.innerHTML = "";

        if (state.voicesFallbackActive) {
            const fallbackLabel = document.createElement("option");
            fallbackLabel.value = "";
            fallbackLabel.disabled = true;
            fallbackLabel.textContent = "Голоса по умолчанию (сервер недоступен)";
            selectEl.appendChild(fallbackLabel);
        }

        const withGroups = selectEl.id === "voiceSelectRu";
        const primary = list.filter((v) => !v.backup);
        const backup = list.filter((v) => v.backup);

        if (withGroups) {
            if (primary.length) {
                const primaryGroup = document.createElement("optgroup");
                primaryGroup.label = "Лучшие голоса";
                primary.forEach((voice) => primaryGroup.appendChild(buildOption(voice)));
                selectEl.appendChild(primaryGroup);
            }
            if (backup.length) {
                const backupGroup = document.createElement("optgroup");
                backupGroup.label = "Запасной надёжный";
                backup.forEach((voice) => backupGroup.appendChild(buildOption(voice)));
                selectEl.appendChild(backupGroup);
            }
        } else {
            list.forEach((voice) => selectEl.appendChild(buildOption(voice)));
        }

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
