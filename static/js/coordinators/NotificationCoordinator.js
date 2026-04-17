export default class NotificationCoordinator {
    constructor(options = {}) {
        this.app = options.app;
        this.notify = options.notify;
        this.stateManager = options.stateManager;
        this.elements = options.elements;
        this.presetLabels = options.presetLabels || {};
        this.updateResultCardView = options.updateResultCardView;
    }

    setStatus(type, message) {
        const panel = document.getElementById("statusPanel");
        if (!panel) return;
        const base =
            "synthesis-status-panel mt-4 rounded-xl border bg-slate-900/60 p-3 text-sm transition-all duration-300";
        const idleEl = panel.querySelector(".status-idle");
        const procEl = panel.querySelector(".status-processing");
        const succEl = panel.querySelector(".status-success");
        const errEl = panel.querySelector(".status-error");
        const retryWrap = document.getElementById("statusRetryWrap");
        const statusMessageEl = document.getElementById("statusMessage");

        const hideRows = () => {
            idleEl?.classList.add("hidden");
            procEl?.classList.add("hidden");
            succEl?.classList.add("hidden");
            errEl?.classList.add("hidden");
        };

        if (type === "idle") {
            clearTimeout(this.app?._statusSuccessTimer);
            this.app._statusSuccessTimer = null;
            hideRows();
            panel.className = `hidden synthesis-status-panel-hidden ${base}`;
            panel.setAttribute("aria-hidden", "true");
            if (typeof this.app?.hideBootProgress === "function") {
                this.app.hideBootProgress();
            }
            if (idleEl) idleEl.textContent = "Готово к синтезу";
            retryWrap?.classList.add("hidden");
            if (statusMessageEl) statusMessageEl.textContent = "";
            return;
        }

        const tone =
            type === "success"
                ? "border-emerald-500/45 shadow-[0_8px_26px_rgba(16,185,129,0.18)]"
                : type === "error"
                    ? "border-rose-500/45 shadow-[0_8px_26px_rgba(244,63,94,0.18)]"
                    : "border-amber-500/45 shadow-[0_8px_26px_rgba(245,158,11,0.16)]";
        panel.className = `status-panel ${base} ${tone} status-${type}`;
        panel.removeAttribute("aria-hidden");
        hideRows();
        retryWrap?.classList.toggle("hidden", type !== "error");

        if (type === "processing" && procEl) {
            procEl.classList.remove("hidden");
            if (message) procEl.textContent = message;
        } else if (type === "success" && succEl) {
            succEl.classList.remove("hidden");
            if (message) succEl.textContent = message;
        } else if (type === "error" && errEl) {
            errEl.classList.remove("hidden");
            const errSpan = document.getElementById("statusErrorText");
            const plain = String(message || "").replace(/^Ошибка:\s*/i, "").trim();
            if (errSpan) errSpan.textContent = plain || "—";
        }
        if (statusMessageEl) statusMessageEl.textContent = message || "";

        if (type !== "processing" && typeof this.app?.hideBootProgress === "function") {
            this.app.hideBootProgress();
        }
    }

    getSynthesisPresetSubline() {
        const presetId = this.elements.qualityPreset?.value || this.stateManager.get("activePreset") || "custom";
        const presetLabel = this.presetLabels[presetId] || presetId;
        const rawFmt = this.elements.format?.value || "mp3";
        const fmt =
            rawFmt === "oggopus" ? "OGG Opus" : rawFmt === "lpcm" ? "LPCM" : "MP3";
        const sr = this.elements.sampleRate?.value || "48000";
        const srLabel = sr === "48000" ? "48 kHz" : sr === "16000" ? "16 kHz" : "8 kHz";
        return `${presetLabel} · ${fmt} · ${srLabel}`;
    }

    updateSynthesisHint() {
        const el = document.getElementById("synthesisStatusHint");
        if (!el) return;
        el.classList.remove("synthesis-hint--ok", "synthesis-hint--processing");
        if (this.stateManager.get("isProcessing")) {
            el.classList.add("synthesis-hint--processing");
            el.innerHTML =
                '<span class="synthesis-hint__line"><span class="synthesis-hint__spin" aria-hidden="true"></span>Синтез...</span>';
            return;
        }
        const text = (this.elements.text?.value || "").trim();
        const payload = this.stateManager.get("mixedLanguagePayload");
        if (!text) {
            el.textContent = "Введите текст для начала";
            return;
        }
        if (payload && (!this.stateManager.get("selectedVoiceRu") || !this.stateManager.get("selectedVoiceEn"))) {
            el.textContent = "Выберите голос для русского и английского";
            return;
        }
        if (!payload && !this.stateManager.get("selectedVoice")) {
            el.textContent = "Выберите голос";
            return;
        }
        el.classList.add("synthesis-hint--ok");
        el.innerHTML = `<span class="synthesis-hint__line">Готово к синтезу</span><span class="synthesis-hint__meta">${this.getSynthesisPresetSubline()}</span>`;
    }

    setResultRuntimeWarnings(warnings = []) {
        if (this.app.resultCard?.setResultRuntimeWarnings) {
            return this.app.resultCard.setResultRuntimeWarnings(warnings);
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

    updateResultCard({ status = "idle", message = "" } = {}) {
        if (this.app.resultCard?.updateResultCard) {
            return this.app.resultCard.updateResultCard({ status, message });
        }
        return this.updateResultCardView(this.elements, this.app.state, { status, message });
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
