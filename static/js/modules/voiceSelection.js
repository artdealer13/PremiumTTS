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
        const { log = true } = options;
        const previousVoice = app.stateManager?.get("selectedVoiceRu") ?? app.state.selectedVoiceRu;
        app.stateManager?.set("selectedVoiceRu", id);
        if (log && id !== previousVoice) {
            app.log("voice_selected", {
                voice_id: id,
                lang: "ru-RU",
                mode: app.state.mixedLanguagePayload ? "mixed" : "single",
                ui_mixed: app.state.mixedLanguageUI,
                previous_voice: previousVoice,
            });
        }
    };

    const selectVoiceEn = (id, options = {}) => {
        const { log = true } = options;
        const previousVoice = app.stateManager?.get("selectedVoiceEn") ?? app.state.selectedVoiceEn;
        app.stateManager?.set("selectedVoiceEn", id);
        if (log && id !== previousVoice) {
            app.log("voice_selected", {
                voice_id: id,
                lang: "en-US",
                mode: app.state.mixedLanguagePayload ? "mixed" : "single",
                ui_mixed: app.state.mixedLanguageUI,
                previous_voice: previousVoice,
            });
        }
    };

    const ensureValidVoiceSelection = () => {
        ensureValidVoiceSelectionView(app.state, voicesByLanguage);
    };

    const renderVoiceSelects = () => {
        const stateSnapshot = app.stateManager?.getAll?.() || app.state;
        renderVoiceSelectsView(app.elements, stateSnapshot, voicesByLanguage);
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
