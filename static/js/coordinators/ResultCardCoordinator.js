export default class ResultCardCoordinator {
    constructor(options = {}) {
        this.app = options.app;
        this.stateManager = options.stateManager;
        this.elements = options.elements;
        this.resultCard = options.resultCard || null;
        this.preflight = options.preflight || null;
        this.updateResultCardView = options.updateResultCardView;
        this.collectPreflightWarningsView = options.collectPreflightWarningsView;
        this.renderPreflightPanel = options.renderPreflightPanel;
        this.maxTextLength = options.maxTextLength;
        this.detectMixedLanguageContent = options.detectMixedLanguageContent;
    }

    updateResultCard({ status = "idle", message = "" } = {}) {
        if (this.resultCard?.updateResultCard) {
            return this.resultCard.updateResultCard({ status, message });
        }
        return this.updateResultCardView(this.elements, this.app.state, { status, message });
    }

    collectPreflightWarnings() {
        const getState = (key, defaultValue = null) => {
            if (typeof this.app.safeGetState === "function") {
                return this.app.safeGetState(key, defaultValue);
            }
            const value = this.stateManager?.get?.(key);
            const fallback = this.app.state?.[key];
            const resolved = value == null ? fallback : value;
            return resolved == null ? defaultValue : resolved;
        };

        return this.collectPreflightWarningsView({
            rawText: this.elements.text?.value || "",
            maxLength: this.maxTextLength,
            mixedLanguageUI: getState("mixedLanguageUI", false),
            mixedLanguagePayload: getState("mixedLanguagePayload", false),
            selectedVoiceRu: getState("selectedVoiceRu", null),
            selectedVoiceEn: getState("selectedVoiceEn", null),
            isOnline: typeof navigator === "undefined" ? true : navigator.onLine,
            detectMixedLanguageContent: this.detectMixedLanguageContent,
        });
    }

    setResultRuntimeWarnings(warnings = []) {
        if (this.resultCard?.setResultRuntimeWarnings) {
            return this.resultCard.setResultRuntimeWarnings(warnings);
        }

        const getState = (key, defaultValue = null) => {
            if (typeof this.app.safeGetState === "function") {
                return this.app.safeGetState(key, defaultValue);
            }
            const value = this.stateManager?.get?.(key);
            const fallback = this.app.state?.[key];
            const resolved = value == null ? fallback : value;
            return resolved == null ? defaultValue : resolved;
        };

        const setState = (key, value) => {
            if (typeof this.app.safeSetState === "function") {
                this.app.safeSetState(key, value);
                return;
            }
            if (this.stateManager?.set) {
                this.stateManager.set(key, value);
            }
            if (this.app.state && typeof this.app.state === "object") {
                this.app.state[key] = value;
            }
        };

        const existing = getState("resultCardWarnings", {
            preflight: [],
            runtime: [],
        });
        setState("resultCardWarnings", {
            ...existing,
            runtime: (warnings || []).filter(Boolean),
        });
        return null;
    }

    updatePreflightPanel() {
        const getState = (key, defaultValue = null) => {
            if (typeof this.app.safeGetState === "function") {
                return this.app.safeGetState(key, defaultValue);
            }
            const value = this.stateManager?.get?.(key);
            const fallback = this.app.state?.[key];
            const resolved = value == null ? fallback : value;
            return resolved == null ? defaultValue : resolved;
        };

        const setState = (key, value) => {
            if (typeof this.app.safeSetState === "function") {
                this.app.safeSetState(key, value);
                return;
            }
            if (this.stateManager?.set) {
                this.stateManager.set(key, value);
            }
            if (this.app.state && typeof this.app.state === "object") {
                this.app.state[key] = value;
            }
        };

        const warnings = this.collectPreflightWarnings();
        const existing = getState("resultCardWarnings", {
            preflight: [],
            runtime: [],
        });
        setState("resultCardWarnings", {
            ...existing,
            preflight: warnings,
        });

        if (this.resultCard?.renderResultCardWarnings) {
            return this.resultCard.renderResultCardWarnings();
        }

        return this.renderPreflightPanel(this.elements.preflightPanel, this.elements.preflightList, warnings);
    }

    showAudioWaitingState() {
        const sec = this.elements.audioSection;
        const wait = document.getElementById("audioWaitingBlock");
        if (!sec) return;
        sec.classList.remove("hidden");
        sec.classList.add("block", "audio-section--waiting");
        wait?.classList.remove("hidden");
        if (this.elements.audioPlayer) this.elements.audioPlayer.classList.add("hidden");
        this.elements.resultWaveform?.classList.add("result-waveform--waiting");
        if (this.elements.resultTextPreview) {
            const text = (this.elements.text?.value || "").trim();
            this.elements.resultTextPreview.textContent = text
                ? `${text.slice(0, 140)}${text.length > 140 ? "..." : ""}`
                : "Подготавливаем итоговое аудио";
        }
        this.updateResultCard({
            status: "processing",
            message: "Идёт синтез аудио...",
        });
    }
}
