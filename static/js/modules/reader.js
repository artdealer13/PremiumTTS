function escapeHtml(value) {
    return (value || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/\"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

export class ReaderModule {
    constructor(options = {}) {
        this.state = options.state;
        this.elements = options.elements;
        this.notify = options.notify;
        this.resources = options.resources || {};
    }

    toggle(forceValue = null) {
        this.state.readerModeActive = forceValue ?? !this.state.readerModeActive;

        const active = this.state.readerModeActive;
        this.elements.readerModeToggle?.classList.toggle("reader-active", active);
        this.elements.readerModeToggle?.classList.toggle("ring-2", active);
        this.elements.readerModeToggle?.classList.toggle("ring-indigo-400", active);
        this.elements.readerModeToggle?.classList.toggle("bg-indigo-500/30", active);

        // processTextBtn виден только когда reader mode активен
        this.elements.processTextBtn?.classList.toggle("hidden", !active);

        if (active) {
            this.elements.readerPanel?.classList.remove("hidden");
            this.elements.readerPanel?.classList.add("block");
            this.updatePreview();
            this.notify?.show("✨ Режим чтения включён", "info");
            return;
        }

        this.elements.readerPanel?.classList.add("hidden");
        this.elements.readerPanel?.classList.remove("block");

        if (this.resources.readerPlayer) {
            this.resources.readerPlayer.destroy();
            this.resources.readerPlayer = null;
        }
    }

    processPlainTextToReader() {
        const text = (this.elements.text?.value || "").trim();
        if (!text) {
            this.notify?.show("Сначала вставьте текст в поле ввода.", "warning");
            return;
        }

        if (!this.state.readerModeActive) {
            this.toggle(true);
        }

        this.updatePreview();
        this.notify?.show("✅ HTML-подсветка построена без синтеза аудио.", "success");
    }

    updatePreview() {
        if (!this.state.readerModeActive) return;
        const text = (this.elements.text?.value || "").trim();
        if (!text || !this.elements.readerPreview || !this.elements.readerPlayerContainer) return;

        const { html, wordCount, enTerms } = ReaderModule.textToSmartSpans(text);
        this.elements.readerPreview.innerHTML = html;
        this.elements.readerPlayerContainer.innerHTML = "";

        if (this.resources.readerPlayer) {
            this.resources.readerPlayer.destroy();
            this.resources.readerPlayer = null;
        }

        this._updateStats(wordCount, enTerms, null);
    }

    setupFromSynthesis(data) {
        if (!this.elements.readerPlayerContainer || !this.elements.readerPreview) return;

        this.elements.readerPreview.innerHTML = "";
        if (!this.resources.readerPlayer) {
            this.resources.readerPlayer = new HighlightPlayer(this.elements.readerPlayerContainer, { wordLevel: true });
        }

        this.resources.readerPlayer.load(data.file_url, data.segments || [], data.alignment_map || null);
        setTimeout(() => this.resources.readerPlayer.play(), 120);

        const wordCount = (data.segments || []).reduce((acc, s) => {
            const words = (s.text || "").trim().split(/\s+/).filter(Boolean);
            return acc + words.length;
        }, 0);

        const enTerms = (data.segments || []).filter((s) => s.language === "en-US").reduce((acc, s) => {
            const words = (s.text || "").trim().split(/\s+/).filter(Boolean);
            return acc + words.length;
        }, 0);

        this._updateStats(wordCount, enTerms, data.processing_time_ms || null);
        this.elements.readerPanel?.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    _updateStats(wordCount, enTerms, processingMs) {
        if (!this.elements.readerStats) return;
        let html = `<span class="reader-stat-badge">${wordCount} слов</span>`;
        if (enTerms) html += `<span class="reader-stat-badge en">🇺🇸 ${enTerms} EN</span>`;
        if (processingMs) html += `<span class="reader-stat-badge">${(processingMs / 1000).toFixed(1)}с</span>`;
        this.elements.readerStats.innerHTML = html;
    }

    static textToSmartSpans(text) {
        const isMostlyLatin = (word) => {
            const lat = (word.match(/[a-zA-Z]/g) || []).length;
            const cyr = (word.match(/[а-яёА-ЯЁ]/g) || []).length;
            return lat > 0 && lat >= cyr;
        };

        const stripPunct = (s) => s
            .replace(/^[«\"'([\-–—]+/g, "")
            .replace(/[»\"'.!?,;:)\]–—]+$/g, "");

        const tokenPattern = /(\s+|[«\""][^»\""]+[»\""]|[\p{L}\p{N}]+(?:[-–—'][\p{L}\p{N}]+)*|[^\s\p{L}\p{N}])/gu;
        const paragraphs = text.split(/\n\s*\n|\n/).filter((p) => p.trim());

        let wordIdx = 0;
        let enTerms = 0;
        let html = "";

        for (const para of paragraphs) {
            html += '<p class="rm-para">';
            const tokens = para.trim().match(tokenPattern) || [];

            for (const token of tokens) {
                if (/^\s+$/.test(token)) {
                    html += token;
                    continue;
                }

                const core = stripPunct(token);
                if (!core || !/[a-zA-Zа-яёА-ЯЁ]/.test(core)) {
                    html += token;
                    continue;
                }

                const langClass = isMostlyLatin(core) ? "lang-en" : "lang-ru";
                if (langClass === "lang-en") enTerms += 1;
                html += `<span class="rm-word ${langClass}" id="rm-w-${wordIdx}" data-idx="${wordIdx}">${escapeHtml(token)}</span>`;
                wordIdx += 1;
            }

            html += "</p>";
        }

        return { html, wordCount: wordIdx, enTerms };
    }
}

export default ReaderModule;
