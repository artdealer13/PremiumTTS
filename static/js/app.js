import api from "./modules/api.js";
import NotificationCenter from "./modules/notifications.js";
import VoicePresets from "./modules/presets.js";
import ReaderModule from "./modules/reader.js";
import HistoryModule from "./modules/history.js";
import SynthesisModule from "./modules/synthesis.js";

const fallbackVoices = {
    "ru-RU": [
        { id: "jane", name: "Джейн", emoji: "👩" },
        { id: "filipp", name: "Филипп", emoji: "👨" },
        { id: "ermil", name: "Ермил", emoji: "👨" },
    ],
    "en-US": [
        { id: "john", name: "John", emoji: "👨" },
    ],
};
let voices = { ...fallbackVoices };
const byId = (id) => document.getElementById(id);

function ensureSessionId() {
    let id = localStorage.getItem("session_id");
    if (!id) {
        id = crypto.randomUUID
            ? crypto.randomUUID()
            : (Date.now().toString(36) + Math.random().toString(36).slice(2));
        localStorage.setItem("session_id", id);
    }
    return id;
}
const SESSION_ID = ensureSessionId();

class PremiumApp {
    constructor() {
        this.frontendHealth = {
            broken: false,
            errorCount: 0,
            lastError: null,
        };
        this.synthesisTelemetry = {
            startedAt: null,
            textLength: 0,
            language: null,
            completed: false,
        };
        this.state = {
            currentLanguage: localStorage.getItem("pref_language") || "ru-RU",
            mixedLanguageMode: false,
            readerModeActive: false,
            selectedVoice: null,
            selectedVoiceRu: localStorage.getItem("pref_voice_ru") || "jane",
            selectedVoiceEn: localStorage.getItem("pref_voice_en") || "john",
            isProcessing: false,
            activePreset: "custom",
            isApplyingPreset: false,
        };
        this.resources = { readerPlayer: null, currentAudioUrl: null, currentController: null };
        this.elements = {
            // === Форма синтеза ===
            ttsForm: byId("ttsForm"),
            text: byId("text"),
            synthesisBtn: byId("synthesisBtn"),
            statusMessage: byId("statusMessage"),

            // === Управление языком и режимами ===
            mixToggle: byId("mixToggle"),
            readerModeToggle: byId("readerModeToggle"),
            processTextBtn: byId("processTextBtn"),
            languageOptions: Array.from(
                document.querySelectorAll(".language-option")
            ),

            // === Уведомления ===
            toastContainer: byId("toastContainer"),

            // === Выбор голосов ===
            singleVoiceSection: byId("singleVoiceSection"),
            dualVoiceSection: byId("dualVoiceSection"),
            voiceGrid: byId("voiceGrid"),
            voiceGridRu: byId("voiceGridRu"),
            voiceGridEn: byId("voiceGridEn"),

            // === Настройки синтеза ===
            qualityPreset: byId("qualityPreset"),
            format: byId("format"),
            sampleRate: byId("sampleRate"),
            speed: byId("speed"),
            emotion: byId("emotion"),
            style: byId("style"),
            useSsml: byId("useSsml"),

            // === Прогресс синтеза ===
            progressSection: byId("progressSection"),
            progressFill: byId("progressFill"),
            progressText: byId("progressText"),
            estimatedTime: byId("estimatedTime"),
            currentChunk: byId("currentChunk"),
            totalChunks: byId("totalChunks"),
            progressPercent: byId("progressPercent"),

            // === Reader mode ===
            readerPanel: byId("readerPanel"),
            readerPreview: byId("readerPreview"),
            readerPlayerContainer: byId("readerPlayerContainer"),
            readerStats: byId("readerStats"),

            // === История и статистика ===
            filesList: byId("filesList"),
            myHistoryList: byId("myHistoryList"),
            userStats: byId("userStats"),

            // === Плеер и результаты ===
            audioSection: byId("audioSection"),
            audioPlayer: byId("audioPlayer"),
            audioFileName: byId("audioFileName"),
            audioDownloadBtn: byId("audioDownloadBtn"),
        };

        this.notify = new NotificationCenter({ statusEl: this.elements.statusMessage, toastContainer: this.elements.toastContainer });
        this.reader = new ReaderModule({ state: this.state, elements: this.elements, notify: this.notify, resources: this.resources });
        this.presets = new VoicePresets({ state: this.state, elements: this.elements, notify: this.notify });
        this.history = new HistoryModule({ api, elements: this.elements, notify: this.notify, onPlayFile: (url, name) => this.playAudio(url, name) });
        this.synthesis = new SynthesisModule({
            api,
            state: this.state,
            elements: this.elements,
            notify: this.notify,
            reader: this.reader,
            resources: this.resources,
            onAudioReady: (payload) => {
                this.synthesisTelemetry.completed = true;
                this.onSynthesisSuccess();
                this.playAudio(payload.audioUrl, payload.filename, payload.fileSize);
                this.reportFrontendEvent({
                    event: "synthesis_completed",
                    severity: "info",
                    data: {
                        length: this.synthesisTelemetry.textLength,
                        duration_ms: this.synthesisTelemetry.startedAt
                            ? Date.now() - this.synthesisTelemetry.startedAt
                            : null,
                        language: this.synthesisTelemetry.language || this.state.currentLanguage,
                    },
                });
            },
            onDone: () => {
                this.onProcessingEnd();
                if (this.synthesisTelemetry.startedAt && !this.synthesisTelemetry.completed) {
                    const lastApiError = window.__lastApiError || {};
                    this.onSynthesisError(lastApiError.message || "Synthesis failed");
                    this.reportFrontendEvent({
                        event: "synthesis_failed",
                        severity: "error",
                        data: {
                            message: lastApiError.message || "Synthesis failed",
                            code: lastApiError.code || null,
                        },
                    });
                }
                this.clearSynthesisStarted();
                this.synthesisTelemetry.startedAt = null;
                this.history.loadAll();
            },
        });

        this.setupFrontendDiagnostics();
        this.reportAbandonedSynthesisIfAny();
        this.bindEvents();
        this.loadVoices();
        this.history.bind();
        this.history.loadAll();
        this.reportFrontendEvent({
            event: "app_boot_ok",
            source: "browser",
            severity: "info",
            data: {
                userAgent: navigator.userAgent,
                url: window.location.href,
            },
        });
        this.setStatus("idle", "Готово к синтезу");
        this.updateCharCount();
    }

    setupFrontendDiagnostics() {
        window.__frontendHealth = this.frontendHealth;
        this.logFrontend("info", "app_init", "Frontend diagnostics initialized", {
            href: window.location.href,
        });

        window.addEventListener("error", (event) => {
            this.markFrontendBroken(
                "fatal",
                "frontend_boot_fail",
                event?.message || "Unhandled window error",
                {
                    stack: event?.error?.stack || null,
                    filename: event?.filename || null,
                    line: event?.lineno || null,
                    col: event?.colno || null,
                    reason: null,
                    userAgent: navigator.userAgent,
                    url: window.location.href,
                }
            );
        });

        window.addEventListener("unhandledrejection", (event) => {
            const reason = event?.reason;
            const message = reason?.message || String(reason || "Unhandled promise rejection");
            this.markFrontendBroken("fatal", "frontend_boot_fail", message, {
                reason: String(event?.reason),
                stack: event?.reason?.stack || null,
                filename: null,
                line: null,
                col: null,
                userAgent: navigator.userAgent,
                url: window.location.href,
            });
        });
    }

    markFrontendBroken(level, event, message, details = null) {
        this.frontendHealth.broken = true;
        this.frontendHealth.errorCount += 1;
        this.frontendHealth.lastError = {
            event,
            message,
            ts: new Date().toISOString(),
        };
        window.__frontendBroken = true;
        this.reportFrontendEvent({
            event,
            source: "browser",
            severity: level,
            message,
            data: details,
        });
    }

    reportEvent({ event, source = "browser", severity = "info", message = "", details = null }) {
        return this.logFrontend(severity, event, message, details, source);
    }

    log(event, details = {}) {
        return this.reportFrontendEvent({
            event,
            severity: "info",
            data: details,
        });
    }

    reportFrontendEvent(raw = {}) {
        const base = {
            route: window.location.pathname,
            session_id: SESSION_ID,
            ts: new Date().toISOString(),
            source: raw.source || "browser",
        };
        const payload = { ...base, ...raw };
        const {
            event = "frontend_event",
            source = "browser",
            severity = "info",
            message = "",
            route,
            session_id,
            request_id,
            ts,
            data,
            details,
            ...extraData
        } = payload;

        return this.logFrontend(
            severity,
            event,
            message,
            details ?? data ?? extraData,
            source,
            {
                route,
                session_id,
                request_id,
                ts,
                data: data ?? details ?? extraData,
            }
        );
    }

    markSynthesisStarted() {
        sessionStorage.setItem("synthesis_started", String(Date.now()));
    }

    clearSynthesisStarted() {
        sessionStorage.removeItem("synthesis_started");
    }

    reportAbandonedSynthesisIfAny() {
        const started = sessionStorage.getItem("synthesis_started");
        if (!started) return;

        const startedAt = Number(started);
        if (Number.isFinite(startedAt)) {
            this.reportFrontendEvent({
                event: "synthesis_abandoned",
                source: "browser",
                severity: "warn",
                abandoned_after_ms: Date.now() - startedAt,
            });
        }
        sessionStorage.removeItem("synthesis_started");
    }

    async logFrontend(level, event, message, details = null, source = "browser", meta = {}) {
        const payload = {
            level,
            source,
            event,
            message,
            details,
            url: window.location.href,
            ts: new Date().toISOString(),
            ...meta,
        };

        const marker = `[FRONTEND/${String(level || "info").toUpperCase()}]`;
        if (level === "fatal" || level === "error") {
            console.error(marker, event, message, details || "");
        } else if (level === "warning") {
            console.warn(marker, event, message, details || "");
        } else {
            console.info(marker, event, message, details || "");
        }

        try {
            await api.logFrontend(payload);
        } catch (error) {
            console.warn("[FRONTEND/WARN] failed to send frontend log", error?.message || error);
        }
    }

    async loadVoices() {
        try {
            const payload = await api.getVoices();
            const definitions = payload?.voices || {};
            voices = {
                "ru-RU": (definitions["ru-RU"]?.voices || fallbackVoices["ru-RU"])
                    .map((voice) => ({
                        id: voice.id,
                        name: voice.name || voice.id,
                        emoji: voice.gender === "male" ? "👨" : "👩",
                    })),
                "en-US": (definitions["en-US"]?.voices || fallbackVoices["en-US"])
                    .map((voice) => ({
                        id: voice.id,
                        name: voice.name || voice.id,
                        emoji: voice.gender === "male" ? "👨" : "👩",
                    })),
            };
            this.logFrontend("info", "voices_loaded", "Voice definitions loaded", {
                ruCount: voices["ru-RU"]?.length || 0,
                enCount: voices["en-US"]?.length || 0,
            });
        } catch {
            voices = { ...fallbackVoices };
            this.logFrontend("warning", "voices_fallback", "Using fallback voices due to /voices error");
        }

        this.ensureValidVoiceSelection();
        this.renderVoices();
    }

    ensureValidVoiceSelection() {
        const ruVoices = voices["ru-RU"] || [];
        const enVoices = voices["en-US"] || [];
        const currentVoices = voices[this.state.currentLanguage] || [];

        if (!ruVoices.some((voice) => voice.id === this.state.selectedVoiceRu)) {
            this.state.selectedVoiceRu = ruVoices[0]?.id || null;
        }
        if (!enVoices.some((voice) => voice.id === this.state.selectedVoiceEn)) {
            this.state.selectedVoiceEn = enVoices[0]?.id || null;
        }
        if (!currentVoices.some((voice) => voice.id === this.state.selectedVoice)) {
            this.state.selectedVoice = currentVoices[0]?.id || null;
        }
    }

    bindEvents() {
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

        this.elements.ttsForm?.addEventListener("submit", async (event) => {
            const text = (this.elements.text?.value || "").trim();
            if (text) {
                this.onProcessingStart();
                this.markSynthesisStarted();
                this.synthesisTelemetry.startedAt = Date.now();
                this.synthesisTelemetry.textLength = text.length;
                this.synthesisTelemetry.language = this.state.currentLanguage;
                this.synthesisTelemetry.completed = false;
                this.reportFrontendEvent({
                    event: "synthesis_started",
                    severity: "info",
                    data: {
                        length: text.length,
                        language: this.state.currentLanguage,
                    },
                });
            }
            try {
                await this.synthesis.handleSubmit(event);
            } catch (error) {
                this.onSynthesisError(error?.message || "Synthesis failed");
                this.clearSynthesisStarted();
                this.reportFrontendEvent({
                    event: "synthesis_failed",
                    severity: "error",
                    data: {
                        message: error?.message || "Synthesis failed",
                        code: error?.code || null,
                    },
                });
                throw error;
            }
        });
        this.elements.synthesisBtn?.addEventListener("click", () => {
            // Keep explicit click binding in case button type/markup changes.
            this.elements.ttsForm?.requestSubmit();
        });
        this.elements.mixToggle?.addEventListener("click", () => this.toggleMixedMode());
        this.elements.readerModeToggle?.addEventListener("click", () => {
            this.reader.toggle();
            const text = (this.elements.text?.value || "").trim();
            const audioSection = this.elements.audioSection;
            this.log("reader_mode_toggle", {
                new_value: this.state.readerModeActive,
                text_len: text.length,
                has_audio_ready: Boolean(audioSection && !audioSection.classList.contains("hidden")),
            });
        });
        this.elements.processTextBtn?.addEventListener("click", () => this.reader.processPlainTextToReader());
        this.elements.languageOptions?.forEach((button) => {
            button.addEventListener("click", () => this.setLanguage(button.dataset.lang));
        });
        this.elements.qualityPreset?.addEventListener("change", (event) => this.presets.apply(event.target.value));
        [this.elements.format, this.elements.sampleRate, this.elements.speed, this.elements.emotion, this.elements.style, this.elements.useSsml].forEach((el) => el?.addEventListener(el.tagName === "INPUT" ? "input" : "change", () => this.presets.markCustom()));
        this.elements.text?.addEventListener("input", () => this.reader.updatePreview());
        this.elements.text?.addEventListener("input", () => this.updateCharCount());
        this.setupUploadHandlers();
        this.setupTermLayerHint();
        this.setupCancelHandler();
        this.setupConfirmModal();
        this.patchSynthesisProgress();

        document.addEventListener("click", (e) => {
            const btn = e.target.closest("button, [role='button'], .btn, [data-action]");
            if (!btn) return;

            const isDisabled = btn.disabled || btn.classList.contains("disabled") ||
                               btn.getAttribute("aria-disabled") === "true";

            const onclick = btn.getAttribute("onclick") || "";
            const canBeBlocked =
                btn.id === "synthesisBtn"
                || onclick.includes("deleteAllFiles")
                || onclick.includes("cleanupFiles")
                || btn.dataset.action === "delete-all"
                || btn.dataset.action === "cleanup";

            if (isDisabled && canBeBlocked) {
                const eventPayload = {
                    event: "click_disabled_button",
                    severity: "warn",
                    data: {
                        id: btn.id || null,
                        text: btn.textContent?.trim().slice(0, 40) || null,
                        classes: btn.className || null,
                    },
                };
                window.app?.reportFrontendEvent?.({
                    ...eventPayload,
                });
                console.warn("[DIAG] Click on disabled button:", eventPayload);
            }
            if (isDisabled || btn.closest("[disabled]")) {
                const textEl = this.elements.text;
                const reason = this.state.isProcessing ? "Идёт синтез"
                    : !this.state.selectedVoice ? "Выберите голос"
                    : !(textEl?.value || "").trim() ? "Введите текст" : "Действие недоступно";
                this.notify.show(reason, "warning");
            }
        }, { capture: true });

        const clickLog = [];
        document.addEventListener("click", (e) => {
            const now = Date.now();
            const el = e.target.closest("button, [data-action]");
            if (!el) return;

            clickLog.push({ el, ts: now });
            const recent = clickLog.filter((x) => x.el === el && now - x.ts < 1000);
            if (recent.length >= 3) {
                window.app?.reportFrontendEvent?.({
                    event: "rage_click",
                    source: "browser",
                    severity: "warn",
                    data: {
                        id: el.id || null,
                        text: el.textContent?.trim().slice(0, 40) || null,
                        classes: el.className || null,
                    },
                });
                clickLog.length = 0;
            }
        }, { capture: true });
    }

    setupUploadHandlers() {
        const uploadBtn = document.getElementById("uploadBtn");
        const textFile = document.getElementById("textFile");
        uploadBtn?.addEventListener("click", () => {
            const text = document.getElementById("text")?.value || "";
            this.log("file_upload_attempt", {
                element_id: "uploadBtn",
                text_len: text.length,
                ts: Date.now(),
            });
            textFile?.click();
        });
        textFile?.addEventListener("change", (e) => {
            const file = e.target?.files?.[0];
            if (!file) return;
            const reader = new FileReader();
            reader.onload = (ev) => {
                const textEl = document.getElementById("text");
                if (textEl) textEl.value = ev.target?.result || "";
                this.updateCharCount();
                this.log("file_loaded", { name: file.name, size: file.size, type: file.type });
            };
            reader.readAsText(file, "UTF-8");
        });
    }

    updateCharCount() {
        const text = document.getElementById("text")?.value || "";
        const len = text.length;
        const max = 50000;
        const pct = Math.min((len / max) * 100, 100);
        const charCount = document.getElementById("charCount");
        const lengthBar = document.getElementById("lengthBar");
        if (charCount) charCount.textContent = `${len} / ${max}`;
        if (lengthBar) {
            lengthBar.style.width = `${pct}%`;
            lengthBar.className = pct > 90 ? "length-bar danger"
                : pct > 70 ? "length-bar warning" : "length-bar";
        }
    }

    setupTermLayerHint() {
        document.getElementById("termLayerToggle")?.addEventListener("click", () => {
            this.notify.show("Слой терминов доступен в Режиме чтения", "info");
        });
    }

    updateProgress(percent, text, eta) {
        const fill = this.elements.progressFill || document.getElementById("progressFill");
        const label = this.elements.progressText || document.getElementById("progressText");
        const time = this.elements.estimatedTime || document.getElementById("estimatedTime");
        if (fill) fill.style.width = `${percent}%`;
        if (label) label.textContent = text || "";
        if (time) time.textContent = eta ? `~${eta} сек` : "";
    }

    setupConfirmModal() {
        const modal = document.getElementById("confirmModal");
        const cancelBtn = document.getElementById("confirmCancelBtn");
        const okBtn = document.getElementById("confirmOkBtn");
        if (!modal || !cancelBtn || !okBtn) return;

        cancelBtn.addEventListener("click", () => this.closeConfirmModal(false));
        okBtn.addEventListener("click", () => this.closeConfirmModal(true));
        modal.addEventListener("click", (e) => {
            if (e.target === modal) this.closeConfirmModal(false);
        });
    }

    openConfirmModal({ title = "Подтверждение", message = "Продолжить?", confirmText = "Подтвердить" } = {}) {
        const modal = document.getElementById("confirmModal");
        const titleEl = document.getElementById("confirmTitle");
        const messageEl = document.getElementById("confirmMessage");
        const okBtn = document.getElementById("confirmOkBtn");
        if (!modal || !titleEl || !messageEl || !okBtn) return Promise.resolve(false);

        titleEl.textContent = title;
        messageEl.textContent = message;
        okBtn.textContent = confirmText;
        modal.classList.remove("hidden");

        return new Promise((resolve) => {
            this._confirmResolver = resolve;
        });
    }

    closeConfirmModal(confirmed) {
        const modal = document.getElementById("confirmModal");
        if (modal) modal.classList.add("hidden");
        if (this._confirmResolver) {
            this._confirmResolver(Boolean(confirmed));
            this._confirmResolver = null;
        }
    }

    patchSynthesisProgress() {
        if (!this.synthesis?.updateProgress || this.synthesis.__appPatchedProgress) return;
        const original = this.synthesis.updateProgress.bind(this.synthesis);
        this.synthesis.updateProgress = (percent, text = "", estimated = "") => {
            original(percent, text, estimated);
            this.updateProgress(percent, text, estimated);
        };
        this.synthesis.__appPatchedProgress = true;
    }

    setupCancelHandler() {
        document.getElementById("cancelBtn")?.addEventListener("click", () => {
            const controller = this.resources?.currentController;
            if (this.state.isProcessing && controller) {
                controller.abort();
                this.log("synthesis_cancelled_by_user", { ts: Date.now() });
            }
        });
    }

    setStatus(type, message) {
        const panel = document.getElementById("statusPanel");
        if (!panel) return;
        panel.className = `status-panel status-${type}`;
        const statusMessageEl = document.getElementById("statusMessage");
        if (statusMessageEl) statusMessageEl.textContent = message;
        else panel.textContent = message;
    }

    onProcessingStart() {
        this.state.isProcessing = true;
        const cancelBtn = document.getElementById("cancelBtn");
        if (cancelBtn) cancelBtn.hidden = false;
        if (this.elements.synthesisBtn) this.elements.synthesisBtn.disabled = true;
        this.setStatus("processing", "Обрабатываем...");
    }

    onProcessingEnd() {
        this.state.isProcessing = false;
        const cancelBtn = document.getElementById("cancelBtn");
        if (cancelBtn) cancelBtn.hidden = true;
        if (this.elements.synthesisBtn) this.elements.synthesisBtn.disabled = false;
        this.setStatus("idle", "Готово к синтезу");
    }

    onSynthesisSuccess() {
        this.setStatus("success", "Успех: файл создан");
    }

    onSynthesisError(humanMessage) {
        this.setStatus("error", `Ошибка: ${humanMessage}`);
    }

    setLanguage(language) {
        if (!voices[language] || this.state.currentLanguage === language) return;
        const from = this.state.currentLanguage;
        const selectedVoiceBefore = this.state.selectedVoice;
        this.state.currentLanguage = language;
        this.log("language_switch", {
            from,
            to: language,
            selected_voice_before: selectedVoiceBefore,
            ts: Date.now(),
        });

        const currentLanguageVoices = voices[language] || [];
        const selectedIsValid = currentLanguageVoices.some((voice) => voice.id === this.state.selectedVoice);
        if (!selectedIsValid) this.state.selectedVoice = currentLanguageVoices[0]?.id || null;

        this.elements.languageOptions?.forEach((button) => {
            const isActive = button.dataset.lang === language;
            button.classList.toggle("active", isActive);
            button.setAttribute("aria-pressed", isActive ? "true" : "false");
        });

        this.renderVoices();

        const enNotice = document.getElementById("enVoiceNotice");
        if (enNotice) enNotice.classList.toggle("hidden", language !== "en-US");

        localStorage.setItem("pref_language", language);

        const badge = document.getElementById("activeLangBadge");
        if (badge) {
            badge.textContent = language === "ru-RU" ? "🇷🇺 Русский" : "🇺🇸 English";
        }
    }

    renderVoices() {
        this.ensureValidVoiceSelection();
        this.renderVoiceGrid(this.elements.voiceGrid, voices[this.state.currentLanguage], (id) => this.selectVoice(id), this.state.selectedVoice);
        this.renderVoiceGrid(this.elements.voiceGridRu, voices["ru-RU"], (id) => this.selectVoiceRu(id), this.state.selectedVoiceRu);
        this.renderVoiceGrid(this.elements.voiceGridEn, voices["en-US"], (id) => this.selectVoiceEn(id), this.state.selectedVoiceEn);
        if (!this.state.selectedVoice) this.selectVoice((voices[this.state.currentLanguage] || [])[0]?.id || null);
    }

    renderVoiceGrid(container, list = [], onSelect, selectedId) {
        if (!container) return;
        if (list.length === 0) {
            container.innerHTML = Array(3).fill(`
        <div class="voice-card skeleton animate-pulse">
            <div class="voice-avatar bg-slate-700 rounded-full w-10 h-10"></div>
            <div class="voice-name bg-slate-700 rounded w-16 h-3 mt-2"></div>
        </div>`).join("");
            return;
        }
        container.innerHTML = "";

        list.forEach((v) => {
            const card = document.createElement("div");
            card.className = `voice-card ${selectedId === v.id ? "selected" : ""}`;
            card.dataset.voice = v.id;

            const avatarEl = document.createElement("div");
            avatarEl.className = "voice-avatar";
            avatarEl.textContent = v.emoji;

            const nameEl = document.createElement("div");
            nameEl.className = "voice-name";
            nameEl.textContent = v.name;

            const previewBtn = document.createElement("button");
            previewBtn.className = "voice-preview-btn";
            previewBtn.type = "button";
            previewBtn.dataset.preview = v.id;
            previewBtn.innerHTML = '<i class="fas fa-play"></i>';

            card.appendChild(avatarEl);
            card.appendChild(nameEl);
            card.appendChild(previewBtn);

            card.addEventListener("click", () => onSelect(card.dataset.voice));
            previewBtn.addEventListener("click", (event) => {
                event.stopPropagation();
                this.playVoicePreview(previewBtn.dataset.preview, this.resolvePreviewLanguage(container));
            });

            container.appendChild(card);
        });
    }

    resolvePreviewLanguage(container) { if (container === this.elements.voiceGridEn) return "en-US"; return "ru-RU"; }
    selectVoice(id) {
        const previousVoice = this.state.selectedVoice;
        this.state.selectedVoice = id;
        this.log("voice_selected", {
            voice_id: id,
            lang: this.state.currentLanguage,
            mode: this.state.mixedLanguageMode ? "mixed" : "single",
            previous_voice: previousVoice,
        });
        this.renderVoices();
    }
    selectVoiceRu(id) {
        const previousVoice = this.state.selectedVoiceRu;
        this.state.selectedVoiceRu = id;
        this.log("voice_selected", {
            voice_id: id,
            lang: "ru-RU",
            mode: this.state.mixedLanguageMode ? "mixed" : "single",
            previous_voice: previousVoice,
        });
        localStorage.setItem("pref_voice_ru", id);
        this.renderVoices();
    }
    selectVoiceEn(id) {
        const previousVoice = this.state.selectedVoiceEn;
        this.state.selectedVoiceEn = id;
        this.log("voice_selected", {
            voice_id: id,
            lang: "en-US",
            mode: this.state.mixedLanguageMode ? "mixed" : "single",
            previous_voice: previousVoice,
        });
        localStorage.setItem("pref_voice_en", id);
        this.renderVoices();
    }

    toggleMixedMode() {
        this.state.mixedLanguageMode = !this.state.mixedLanguageMode;
        this.elements.singleVoiceSection?.classList.toggle("hidden", this.state.mixedLanguageMode);
        this.elements.dualVoiceSection?.classList.toggle("hidden", !this.state.mixedLanguageMode);
        const text = document.getElementById("text")?.value || "";
        this.log("mixed_mode_toggle", {
            new_value: this.state.mixedLanguageMode,
            language: this.state.currentLanguage,
            voice_ru: this.state.selectedVoiceRu,
            voice_en: this.state.selectedVoiceEn,
            text_has_mixed_chars: /[a-zA-Z]/.test(text) && /[а-яА-Я]/.test(text),
        });
        this.notify.show(this.state.mixedLanguageMode ? "🌐 Mixed mode enabled" : "Single language mode enabled", "info");
    }

    async playVoicePreview(voiceId, language) {
        try {
            const response = await api.getVoicePreview(voiceId, language);
            const audioUrl = URL.createObjectURL(await response.blob());
            const audio = new Audio(audioUrl);
            audio.onended = () => URL.revokeObjectURL(audioUrl);
            await audio.play();
        } catch (error) {
            this.logFrontend("error", "preview_error", error?.message || "Voice preview failed", {
                voiceId,
                language,
            });
            this.notify.show(`Preview error: ${error.message}`, "warning");
        }
    }

    playAudio(url, filename = "audio_file", fileSize = null) {
        if (!this.elements.audioPlayer || !this.elements.audioSection) return;
        this.elements.audioPlayer.src = url;
        this.elements.audioPlayer.load();
        this.elements.audioFileName && (this.elements.audioFileName.textContent = filename);
        this.elements.audioDownloadBtn && (this.elements.audioDownloadBtn.href = url);
        this.elements.audioSection.classList.remove("hidden");
        this.elements.audioSection.classList.add("block");
        if (fileSize && byId("audioFileSize")) byId("audioFileSize").textContent = `${Math.round(fileSize / 1024)} KB`;
        this.elements.audioPlayer.play().catch(() => null);
    }

    async cleanupFiles(days) {
        const confirmed = await this.openConfirmModal({
            title: "Удалить старые файлы?",
            message: `Будут удалены файлы старше ${days} дней. Действие необратимо.`,
            confirmText: "Удалить",
        });
        if (!confirmed) return;
        return this.history.cleanupFiles(days, true);
    }

    async deleteAllFiles() {
        const confirmed = await this.openConfirmModal({
            title: "Удалить все аудиофайлы?",
            message: "Это действие нельзя отменить.",
            confirmText: "Удалить всё",
        });
        if (!confirmed) return;
        return this.history.deleteAllFiles(true);
    }
    processPlainTextToReader() { return this.reader.processPlainTextToReader(); }
}

window.app = new PremiumApp();
