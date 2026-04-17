export default class ReaderCoordinator {
    constructor(options = {}) {
        this.app = options.app;
        this.stateManager = options.stateManager;
        this.elements = options.elements;
        this.notify = options.notify;
        this.maxTextLength = options.maxTextLength;
        this.detectMixedLanguageContent = options.detectMixedLanguageContent;
    }

    updateCharCount() {
        const text = document.getElementById("text")?.value || "";
        const len = text.length;
        const max = this.maxTextLength;
        const charCount = document.getElementById("charCount");
        const maxCharsEl = document.getElementById("maxChars");
        const wrap = document.querySelector(".char-counter");

        if (maxCharsEl) maxCharsEl.textContent = max.toLocaleString("ru-RU");
        if (charCount) {
            charCount.textContent = String(len);
            charCount.classList.toggle("char-count--over", len > max);
        }
        if (wrap) wrap.classList.toggle("char-counter--over", len > max);

        if (len > max) {
            if (!this.app._charLimitWarned) {
                this.app._charLimitWarned = true;
                this.notify?.show(
                    `Текст длиннее лимита (${max} символов). Сократите текст или разбейте на части.`,
                    "warning",
                );
            }
        } else {
            this.app._charLimitWarned = false;
        }
        this.app?.updateSynthesisHint?.();
        this.updateReaderEntryState();
    }

    updateReaderPreview() {
        return this.app?.reader?.updatePreview?.();
    }

    syncMixedLanguagePayload() {
        const text = (this.elements.text?.value || "").trim();
        if (this.stateManager.get("mixedLanguageUI")) {
            this.stateManager.set("mixedLanguagePayload", true);
        } else {
            this.stateManager.set("mixedLanguagePayload", this.detectMixedLanguageContent(text));
        }
    }

    updateReaderEntryState() {
        const btn = this.elements.readerModeToggle;
        if (!btn) return;
        const hasText = Boolean((this.elements.text?.value || "").trim());
        btn.classList.toggle("reader-entry-card--disabled", !hasText);
        btn.setAttribute("aria-disabled", !hasText ? "true" : "false");
    }

    syncAdvancedSummaryFromControls() {
        const fmt = this.elements.format?.value || "—";
        const sr = this.elements.sampleRate?.value || "—";
        const speed = this.elements.speed?.value || "1.0";
        const ssml = this.elements.useSsml?.checked ? "вкл" : "выкл";
        const line = `Формат: ${fmt} · ${sr} Hz · Скорость: ${speed}x · SSML: ${ssml}`;
        if (this.elements.advancedSettingsSummary) {
            this.elements.advancedSettingsSummary.textContent = line;
        }
        this.app?.syncSynthesisMetaSummary?.();
        this.app?.updateSynthesisHint?.();
    }
}
