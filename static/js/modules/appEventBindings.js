export function installAppEventBindings(app) {
    const bootStart = performance.now();
    window.addEventListener("load", () => {
        const tti = Math.round(performance.now() - bootStart);
        window.app?.reportFrontendEvent?.({
            event: "perf_tti",
            source: "browser",
            severity: "info",
            tti_ms: tti,
        });
    });

    document.getElementById("retryVoicesBtn")?.addEventListener("click", () => {
        app.state.voicesLoadError = false;
        app.voiceCoordinator?.loadVoices?.() ?? app.loadVoices();
    });

    app.elements.readerModeToggle?.addEventListener("click", () => {
        const text = (app.elements.text?.value || "").trim();
        if (!text) {
            app.notify.show("Сначала введите текст в поле выше.", "info");
            return;
        }
        app.reader?.toggle();
        const audioSection = app.elements.audioSection;
        app.log("reader_mode_toggle", {
            new_value: app.state.readerModeActive,
            text_len: text.length,
            has_audio_ready: Boolean(audioSection && !audioSection.classList.contains("hidden")),
        });
    });

    app.elements.resultOpenReaderBtn?.addEventListener("click", () => {
        const text = (app.elements.text?.value || "").trim();
        if (!text) {
            app.notify.show("Сначала введите текст для режима чтения.", "info");
            return;
        }
        app.reader?.toggle();
    });

    app.elements.resultShareBtn?.addEventListener("click", () => {
        app.shareCurrentAudio();
    });

    app.elements.resultDeleteBtn?.addEventListener("click", () => {
        app.deleteCurrentAudio();
    });

    app.elements.qualityPreset?.addEventListener("change", (event) => {
        app.presets.apply(event.target.value);
        app.refreshPresetUI();
    });

    [app.elements.format, app.elements.sampleRate, app.elements.speed, app.elements.emotion, app.elements.style, app.elements.useSsml].forEach((el) =>
        el?.addEventListener(el.tagName === "INPUT" ? "input" : "change", () => {
            app.presets.markCustom();
            app.refreshPresetUI();
            app.syncPillsFromControls();
            app.syncSynthesisMetaSummary();
        }),
    );

    app.elements.text?.addEventListener("input", () => app.reader?.updatePreview());
    app.elements.text?.addEventListener("input", () => app.updateCharCount());
    app.elements.text?.addEventListener("input", () => app.syncMixedLanguagePayloadFromText());
    app.elements.text?.addEventListener("input", () => app.updateReaderEntryState());
    app.elements.text?.addEventListener("input", () => app.updatePreflightPanel());
}
