/**
 * Voice Selection Module
 * Manages voice selection, persistence, and UI rendering.
 */

import {
    ensureValidVoiceSelection as ensureValidVoiceSelectionView,
    renderVoiceSelects as renderVoiceSelectsView,
} from "./voicesUI.js";

/**
 * Factory function to create voice selection manager
 * @param {Object} app - PremiumApp instance (needs state, elements, log)
 * @param {Object} voicesByLanguage - Voice definitions by language code
 * @returns {Object} Voice selection API
 */
export function createVoiceSelectionManager(app, voicesByLanguage) {
    const selectVoice = (id, options = {}) => {
        const { log = true, render = true } = options;
        const previousVoice = app.state.selectedVoice;
        app.state.selectedVoice = id;
        if (log && id !== previousVoice) {
            app.log("voice_selected", {
                voice_id: id,
                lang: app.state.currentLanguage,
                mode: app.state.mixedLanguagePayload ? "mixed" : "single",
                ui_mixed: app.state.mixedLanguageUI,
                previous_voice: previousVoice,
            });
        }
        if (render) renderVoices();
    };

    const selectVoiceRu = (id, options = {}) => {
        const { log = true, render = true } = options;
        const previousVoice = app.state.selectedVoiceRu;
        app.state.selectedVoiceRu = id;
        if (log && id !== previousVoice) {
            app.log("voice_selected", {
                voice_id: id,
                lang: "ru-RU",
                mode: app.state.mixedLanguagePayload ? "mixed" : "single",
                ui_mixed: app.state.mixedLanguageUI,
                previous_voice: previousVoice,
            });
        }
        localStorage.setItem("pref_voice_ru", id);
        if (render) renderVoices();
    };

    const selectVoiceEn = (id, options = {}) => {
        const { log = true, render = true } = options;
        const previousVoice = app.state.selectedVoiceEn;
        app.state.selectedVoiceEn = id;
        if (log && id !== previousVoice) {
            app.log("voice_selected", {
                voice_id: id,
                lang: "en-US",
                mode: app.state.mixedLanguagePayload ? "mixed" : "single",
                ui_mixed: app.state.mixedLanguageUI,
                previous_voice: previousVoice,
            });
        }
        localStorage.setItem("pref_voice_en", id);
        if (render) renderVoices();
    };

    const ensureValidVoiceSelection = () => {
        ensureValidVoiceSelectionView(app.state, voicesByLanguage);
    };

    const renderVoiceSelects = () => {
        renderVoiceSelectsView(app.elements, app.state, voicesByLanguage);
    };

    const renderVoices = () => {
        ensureValidVoiceSelection();
        renderVoiceSelects();
        if (!app.state.selectedVoice) {
            app.state.selectedVoice = (voicesByLanguage[app.state.currentLanguage] || [])[0]?.id || null;
        }
        app.updateSynthesisHint?.();
    };

    return {
        selectVoice,
        selectVoiceRu,
        selectVoiceEn,
        ensureValidVoiceSelection,
        renderVoiceSelects,
        renderVoices,
    };
}
