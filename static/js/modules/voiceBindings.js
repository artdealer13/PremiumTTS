export function installVoiceBindings(app) {
    app.elements.mixedLanguageCheckbox?.addEventListener("change", () => {
        app.applyMixedLanguageUI(Boolean(app.elements.mixedLanguageCheckbox?.checked));
        app.updatePreflightPanel();
    });

    app.elements.headerEnToggle?.addEventListener("change", () => {
        app.applyMixedLanguageUI(Boolean(app.elements.headerEnToggle?.checked));
        app.updatePreflightPanel();
    });

    app.elements.voiceSelectRu?.addEventListener("change", (event) => {
        const voiceId = event?.target?.value;
        if (!voiceId) return;
        app.selectVoiceRu(voiceId, { render: false });
        if (!app.state.mixedLanguagePayload) {
            app.selectVoice(voiceId, { log: false, render: false });
        }
        app.renderVoices();
        app.updatePreflightPanel();
    });

    app.elements.voiceSelectEn?.addEventListener("change", (event) => {
        const voiceId = event?.target?.value;
        if (!voiceId) return;
        app.selectVoiceEn(voiceId, { render: false });
        if (!app.state.mixedLanguagePayload) {
            app.selectVoice(voiceId, { log: false, render: false });
        }
        app.renderVoices();
        app.updatePreflightPanel();
    });
}
