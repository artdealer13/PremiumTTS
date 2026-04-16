/**
 * Preflight Validation Manager
 * Manages text validation warnings and UI rendering
 */

import { collectPreflightWarnings as collectWarningsView, renderPreflightPanel } from "./preflight.js";

/**
 * Factory function to create preflight manager
 * @param {Object} config - Configuration object
 * @param {Object} config.app - PremiumApp instance
 * @param {Object} config.detectMixedLanguageContent - Detection function
 * @param {number} config.textMaxLength - Max text length constant
 * @returns {Object} Preflight manager API
 */
export function createPreflightManager(app, detectMixedLanguageContent, textMaxLength) {
    const collectWarnings = () => {
        return collectWarningsView({
            rawText: app.elements.text?.value || "",
            maxLength: textMaxLength,
            mixedLanguageUI: app.state.mixedLanguageUI,
            mixedLanguagePayload: app.state.mixedLanguagePayload,
            selectedVoiceRu: app.state.selectedVoiceRu,
            selectedVoiceEn: app.state.selectedVoiceEn,
            isOnline: typeof navigator === "undefined" ? true : navigator.onLine,
            detectMixedLanguageContent,
        });
    };

    const updatePanel = () => {
        const warnings = collectWarnings();
        app.state.resultCardWarnings.preflight = warnings;
        app.resultCard?.renderResultCardWarnings?.();
        renderPreflightPanel(app.elements.preflightPanel, app.elements.preflightList, warnings);
    };

    return {
        collectWarnings,
        updatePanel,
    };
}
