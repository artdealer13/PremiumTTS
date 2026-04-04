import api from "./modules/api.js";
import NotificationCenter from "./modules/notifications.js";
import VoicePresets from "./modules/presets.js";
import ReaderModule from "./modules/reader.js";
import HistoryModule, { HISTORY_TEXT_KEY, HISTORY_VOICE_KEY } from "./modules/history.js";
import SynthesisModule from "./modules/synthesis.js";
import { installKeyboardShortcuts, formatShortcut } from "./modules/shortcuts.js";
import { installGlobalDragDrop } from "./modules/dragDrop.js";
import * as quickActions from "./modules/quickActions.js";
import * as settingsPersistence from "./modules/settingsPersistence.js";
import { startOnboardingFlow, resetOnboarding } from "./modules/onboarding.js";
import { splitBatchText, countBatchFragments } from "./modules/batchMode.js";
import { createSynthesisErrorHandler } from "./modules/synthesisErrorRecovery.js";
import { tryWebShareFile, copyTextToClipboard } from "./modules/shareUi.js";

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
/** Sprint S1.1/S1.2 — до ответа API показываем skeleton (пустые списки) */
let voices = { "ru-RU": [], "en-US": [] };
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

/** D1 telemetry — флаги в sessionStorage (без текста пользователя). */
const SS_TELEMETRY_HEALTH_OK = "premiumtts_telemetry_health_ok";
const SS_TELEMETRY_QUICK_SETTINGS_FIRST = "premiumtts_telemetry_quick_settings_first";

/** Синхронно с `app/constants.py` → TEXT_MAX_LENGTH */
const TEXT_MAX_LENGTH = 50_000;
/** Sprint 0.1 — лимит размера файла при загрузке в браузер */
const MAX_FILE_UPLOAD_BYTES = 500 * 1024;

/** Sprint 1.3 — эвристика mixed payload без включённого UI */
function detectMixedLanguageContent(text) {
    const t = (text || "").trim();
    if (!t) return false;
    if (/<\s*speak[^>]*>/i.test(t) && /lang\s*=/.test(t)) return true;
    const cyr = (t.match(/[\u0400-\u04FF]/g) || []).length;
    const lat = (t.match(/[A-Za-z]/g) || []).length;
    return cyr >= 8 && lat >= 8;
}

/** Sprint 1.2 — подписи пресетов для бейджа и аккордеона */
const PRESET_LABELS = {
    custom: "Custom",
    quality: "Quality",
    expressive: "Expressive",
    fast: "Fast",
};

export class PremiumApp {
    constructor() {
        this.frontendHealth = {
            broken: false,
            errorCount: 0,
            lastError: null,
            lastApi: null,
            lastNetworkError: null,
            lastAuthHint: null,
            lastHealthPing: null,
            lastSynthesisError: null,
            /** Sprint S3.1 */
            modules: { reader: "ok", voices: "ok", synthesis: "ok", history: "ok" },
        };
        this._serverUnavailableToastShown = false;
        this.synthesisTelemetry = {
            startedAt: null,
            textLength: 0,
            language: null,
            completed: false,
        };
        this.state = {
            currentLanguage: localStorage.getItem("pref_language") || "ru-RU",
            mixedLanguageUI: false,
            mixedLanguagePayload: false,
            readerModeActive: false,
            selectedVoice: null,
            selectedVoiceRu: localStorage.getItem("pref_voice_ru") || "jane",
            selectedVoiceEn: localStorage.getItem("pref_voice_en") || "john",
            isProcessing: false,
            activePreset: "custom",
            isApplyingPreset: false,
            voicesLoading: true,
            voicesLoadError: false,
            voicesFallbackActive: false,
            voiceLoadAttempts: 0,
            /** Sprint P2.3 / S5 — пакет по разделителю --- */
            batchMode:
                typeof localStorage !== "undefined" && localStorage.getItem("pref_batch_mode") === "1",
        };
        /** Sprint S3.3 — принудительный сброс «залипшего» синтеза */
        this._processingSafetyTimer = null;
        /** Sprint L2 — автоскрытие зелёного статус-панели после успеха */
        this._statusSuccessTimer = null;
        /** Sprint 0.2 — однократное предупреждение о превышении лимита символов */
        this._charLimitWarned = false;
        /** Sprint 0.4 — дебаунс toast для disabled-клика по синтезу */
        this._lastDisabledSynthToastAt = 0;
        this.resources = {
            readerPlayer: null,
            currentAudioUrl: null,
            currentController: null,
            lastAudioBlob: null,
            lastAudioFilename: null,
        };
        this.elements = {
            // === Форма синтеза ===
            ttsForm: byId("ttsForm"),
            text: byId("text"),
            synthesisBtn: byId("synthesisBtn"),
            statusMessage: byId("statusMessage"),

            // === Управление языком и режимами ===
            mixedLanguageCheckbox: byId("mixedLanguageCheckbox"),
            headerEnToggle: byId("headerEnToggle"),
            readerModeToggle: byId("readerModePopoverBtn"),

            // === Уведомления ===
            toastContainer: byId("toastContainer"),

            // === Выбор голосов ===
            voiceSelectRu: byId("voiceSelectRu"),
            voiceSelectEn: byId("voiceSelectEn"),
            voiceSelectEnWrap: byId("voiceSelectEnWrap"),

            // === Настройки синтеза ===
            qualityPreset: byId("qualityPreset"),
            advancedSettingsSummary: byId("advancedSettingsSummary"),
            accordionPresetLabel: byId("accordionPresetLabel"),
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
            unifiedHistoryList: byId("unifiedHistoryList"),
            userStats: byId("userStats"),

            // === Плеер и результаты ===
            audioSection: byId("audioSection"),
            audioPlayer: byId("audioPlayer"),
            audioFileName: byId("audioFileName"),
            audioDownloadBtn: byId("audioDownloadBtn"),

            batchModeCheckbox: byId("batchModeCheckbox"),
            batchFragmentCount: byId("batchFragmentCount"),
            batchFragmentCountWrap: byId("batchFragmentCountWrap"),
        };

        this.notify = new NotificationCenter({ statusEl: this.elements.statusMessage, toastContainer: this.elements.toastContainer });
        try {
            this.reader = new ReaderModule({ state: this.state, elements: this.elements, notify: this.notify, resources: this.resources });
        } catch (err) {
            console.error("[Reader] Init failed:", err);
            this.reader = null;
            this.frontendHealth.modules.reader = "failed";
            this.notify?.show("Режим чтения временно недоступен", "warning");
        }
        try {
            this.presets = new VoicePresets({ state: this.state, elements: this.elements, notify: this.notify });
        } catch (err) {
            console.error("[Presets] Init failed:", err);
        }
        try {
            this.history = new HistoryModule({ api, elements: this.elements, notify: this.notify, onPlayFile: (url, name) => this.playAudio(url, name) });
        } catch (err) {
            console.error("[History] Init failed:", err);
            this.frontendHealth.modules.history = "failed";
        }
        try {
            this.synthesis = new SynthesisModule({
            api,
            state: this.state,
            elements: this.elements,
            notify: this.notify,
            reader: this.reader,
            resources: this.resources,
            validateBeforeSynthesis: () => this.validateBeforeSynthesis(),
            applyValidationFailure: (g) => this.applyValidationFailure(g),
            onSetProcessing: (v) => this.setProcessing(v),
            onSynthesisTelemetryStart: (d) => this.onSynthesisTelemetryStart(d),
            onSynthAudioWaiting: () => this.showAudioWaitingState(),
            onSynthesisErrorRecovery: createSynthesisErrorHandler(this),
            onPartialSynthesisUi: ({ active, message }) => {
                this.updatePartialSynthesisBadge(active, message);
            },
            onAudioReady: (payload) => {
                this.synthesisTelemetry.completed = true;
                this.onSynthesisSuccess();
                if (payload.blob) {
                    this.resources.lastAudioBlob = payload.blob;
                    this.resources.lastAudioFilename = payload.filename;
                }
                const fn = payload.filename || this.resources.lastAudioFilename;
                const textRaw = (this.elements.text?.value || "").trim();
                if (fn && textRaw) {
                    try {
                        localStorage.setItem(HISTORY_TEXT_KEY(fn), textRaw.slice(0, 2000));
                        const voiceKey =
                            this.state.mixedLanguagePayload || this.state.mixedLanguageUI
                                ? `${this.state.selectedVoiceRu || ""}|${this.state.selectedVoiceEn || ""}`
                                : this.state.selectedVoice || "";
                        if (voiceKey) localStorage.setItem(HISTORY_VOICE_KEY(fn), voiceKey);
                    } catch {
                        /* ignore quota */
                    }
                }
                quickActions.saveLastSynthesisSnapshot(this.state, this.elements);
                quickActions.pushRecentText(this.elements.text?.value || "");
                this.updatePartialSynthesisBadge(Boolean(payload.partial), payload.partialMessage || "");
                this.playAudio(payload.audioUrl, payload.filename, payload.fileSize);
                this.refreshQuickRepeatUI();
                this.reportFrontendEvent({
                    event: "synthesis_completed",
                    severity: "info",
                    data: {
                        length: this.synthesisTelemetry.textLength,
                        duration_ms: this.synthesisTelemetry.startedAt
                            ? Date.now() - this.synthesisTelemetry.startedAt
                            : null,
                        language: this.synthesisTelemetry.language || this.state.currentLanguage,
                        partial: Boolean(payload.partial),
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
                this.history?.loadAll();
            },
            });
        } catch (err) {
            console.error("[Synthesis] Init failed:", err);
            this.frontendHealth.modules.synthesis = "failed";
            this.notify?.show("Модуль синтеза не инициализирован", "error");
        }

        this.setupFrontendDiagnostics();
        this.reportAbandonedSynthesisIfAny();
        this.bindEvents();
        this.loadVoices();
        try {
            this.history?.bind();
            this.history?.loadAll();
        } catch (err) {
            console.error("[History] bind/load failed:", err);
        }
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
        this.syncBatchModeCheckboxFromState();
        this.updateBatchFragmentCountUI();
        this.syncMixedLanguagePayloadFromText();
        this.setupVisualChrome();
        this.updateSynthesisHint();
        this.updateReaderEntryState();
        if (this.elements.mixedLanguageCheckbox) {
            this.elements.mixedLanguageCheckbox.checked = this.state.mixedLanguageUI;
        }
        this.refreshPresetUI();
        this.initPillControls();
        this.initQuickSettingsPopover();
        this.syncSynthesisMetaSummary();
        this.setupFrontendHealthIndicator();
        this.pingApiHealth();
        setInterval(() => this.pingApiHealth(), 30_000);
        this.initSprint4Features();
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
        this.renderHealthIndicatorUI();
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

    /** Sprint S3.2 — единый гейт перед синтезом */
    validateBeforeSynthesis() {
        const errors = [];
        const text = (this.elements.text?.value || "").trim();
        if (!text) errors.push({ field: "text", message: "Введите текст для синтеза." });
        if (text.length > TEXT_MAX_LENGTH) {
            errors.push({ field: "text", message: `Текст слишком длинный (макс. ${TEXT_MAX_LENGTH} символов).` });
        }
        const mixedPayload = this.state.mixedLanguagePayload ?? this.state.mixedLanguageMode;
        if (mixedPayload && (!this.state.selectedVoiceRu || !this.state.selectedVoiceEn)) {
            errors.push({ field: "voice", message: "Выберите голос для русского и для английского." });
        }
        if (!mixedPayload && !this.state.selectedVoice) {
            errors.push({ field: "voice", message: "Выберите голос." });
        }
        if (typeof navigator !== "undefined" && !navigator.onLine) {
            errors.push({ field: "api", message: "Для синтеза нужно подключение к интернету." });
        }
        if (this.state.batchMode) {
            const parts = splitBatchText(this.elements.text?.value || "");
            if (parts.length < 2) {
                errors.push({
                    field: "text",
                    message:
                        "В пакетном режиме нужно минимум 2 фрагмента. Разделите блоки строкой из трёх дефисов (---) на отдельной строке.",
                });
            }
        }
        return { valid: errors.length === 0, errors };
    }

    applyValidationFailure(gate) {
        const first = gate.errors?.[0];
        if (!first) return;
        this.notify?.show(first.message, "error");
        if (first.field === "text" && this.elements.text) {
            this.elements.text.classList.add("field-error-shake");
            setTimeout(() => this.elements.text?.classList.remove("field-error-shake"), 2000);
            this.elements.text.scrollIntoView({ behavior: "smooth", block: "center" });
        }
        if (first.field === "voice") {
            this.elements.voiceSelectRu?.scrollIntoView({ behavior: "smooth", block: "center" });
            this.elements.voiceSelectRu?.focus();
        }
        if (first.field === "synthesis" && this.elements.synthesisBtn) {
            this.elements.synthesisBtn.classList.add("btn-shake");
            setTimeout(() => this.elements.synthesisBtn?.classList.remove("btn-shake"), 400);
        }
    }

    onSynthesisTelemetryStart(data = {}) {
        this.markSynthesisStarted();
        this.synthesisTelemetry.startedAt = Date.now();
        this.synthesisTelemetry.textLength = data.textLength || 0;
        this.synthesisTelemetry.language = this.state.currentLanguage;
        this.synthesisTelemetry.completed = false;
        this.reportFrontendEvent({
            event: "synthesis_started",
            severity: "info",
            data: {
                length: data.textLength || 0,
                language: this.state.currentLanguage,
            },
        });
    }

    /** Sprint S3.3 */
    setProcessing(value) {
        this.state.isProcessing = value;
        if (value) {
            clearTimeout(this._statusSuccessTimer);
            this._statusSuccessTimer = null;
            clearTimeout(this._processingSafetyTimer);
            this.setStatus("processing", "Синтез...");
            this._processingSafetyTimer = setTimeout(() => {
                console.warn("[Safety] Processing timeout — force reset");
                this.setProcessing(false);
                this.notify?.show("Синтез завис. Попробуйте снова.", "error");
                try {
                    this.resources.currentController?.abort();
                } catch {
                    /* ignore */
                }
            }, 5 * 60 * 1000);
        } else {
            clearTimeout(this._processingSafetyTimer);
            this._processingSafetyTimer = null;
        }
        this.updateSynthesisButtonState();
    }

    updateSynthesisButtonState() {
        const p = this.state.isProcessing;
        const btn = this.elements.synthesisBtn;
        const cancelBtn = document.getElementById("cancelBtn");
        if (btn) {
            btn.hidden = Boolean(p);
            btn.toggleAttribute("hidden", Boolean(p));
            btn.disabled = false;
            btn.classList.toggle("processing", p);
            if (!p) {
                btn.textContent = "Синтезировать";
            }
        }
        if (cancelBtn) {
            cancelBtn.hidden = !p;
            cancelBtn.toggleAttribute("hidden", !p);
        }
        this.updateSynthesisHint();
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
        this.state.voicesLoading = true;
        this.state.voicesLoadError = false;
        this.state.voicesFallbackActive = false;
        const voiceErr = document.getElementById("voiceLoadError");
        if (voiceErr) voiceErr.classList.add("hidden");
        this.renderVoices();

        const VOICE_LOAD_MS = 10_000;
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), VOICE_LOAD_MS);

        try {
            const payload = await api.getVoices({ signal: controller.signal });
            clearTimeout(timeoutId);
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
            this.state.voiceLoadAttempts = 0;
            this.frontendHealth.modules.voices = "ok";
            this.logFrontend("info", "voices_loaded", "Voice definitions loaded", {
                ruCount: voices["ru-RU"]?.length || 0,
                enCount: voices["en-US"]?.length || 0,
            });
        } catch (err) {
            clearTimeout(timeoutId);
            this.state.voiceLoadAttempts = Number(this.state.voiceLoadAttempts || 0) + 1;
            this.showVoiceLoadError(err);
            if (this.state.voiceLoadAttempts >= 2) {
                this.applyFallbackVoices();
            } else {
                voices = { "ru-RU": [], "en-US": [] };
            }
            this.logFrontend("warning", "voices_fallback", "Using fallback voices due to /voices error", {
                reason: err?.message || String(err),
                attempts: this.state.voiceLoadAttempts,
            });
            this.frontendHealth.modules.voices = "degraded";
        } finally {
            this.state.voicesLoading = false;
            this.ensureValidVoiceSelection();
            this.renderVoices();
        }
    }

    showVoiceLoadError(error) {
        this.state.voicesLoadError = true;
        const voiceErr = document.getElementById("voiceLoadError");
        const retryBtn = document.getElementById("retryVoicesBtn");
        if (voiceErr) {
            const text =
                this.state.voiceLoadAttempts >= 2
                    ? "Голоса по умолчанию (сервер недоступен)."
                    : "Не удалось загрузить голоса.";
            voiceErr.textContent = text;
            voiceErr.classList.remove("hidden");
        }
        if (retryBtn) retryBtn.classList.remove("hidden");
        this.notify?.show(
            error?.name === "AbortError" || /timeout/i.test(String(error?.message || ""))
                ? "Не удалось загрузить голоса (таймаут)."
                : "Не удалось загрузить голоса.",
            "warning",
            {
                actionLabel: "Попробовать снова",
                onAction: () => this.loadVoices(),
            },
        );
    }

    applyFallbackVoices() {
        voices = { ...fallbackVoices };
        this.state.voicesFallbackActive = true;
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
            if (this.state.batchMode) {
                event.preventDefault();
                await this.runBatchSynthesis();
                return;
            }
            try {
                await this.synthesis?.handleSubmit(event);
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
        this.elements.mixedLanguageCheckbox?.addEventListener("change", () => {
            this.applyMixedLanguageUI(Boolean(this.elements.mixedLanguageCheckbox?.checked));
        });
        this.elements.batchModeCheckbox?.addEventListener("change", (e) => {
            this.applyBatchMode(Boolean(e.target?.checked));
        });
        this.elements.headerEnToggle?.addEventListener("change", () => {
            this.applyMixedLanguageUI(Boolean(this.elements.headerEnToggle?.checked));
        });
        this.elements.voiceSelectRu?.addEventListener("change", (event) => {
            const voiceId = event?.target?.value;
            if (!voiceId) return;
            this.selectVoiceRu(voiceId);
            if (!this.state.mixedLanguagePayload) {
                this.selectVoice(voiceId);
            }
        });
        this.elements.voiceSelectEn?.addEventListener("change", (event) => {
            const voiceId = event?.target?.value;
            if (!voiceId) return;
            this.selectVoiceEn(voiceId);
        });
        document.getElementById("retryVoicesBtn")?.addEventListener("click", () => {
            this.state.voicesLoadError = false;
            this.loadVoices();
        });
        this.elements.readerModeToggle?.addEventListener("click", () => {
            const text = (this.elements.text?.value || "").trim();
            if (!text) {
                this.notify.show("Сначала введите текст в поле выше.", "info");
                return;
            }
            this.reader?.toggle();
            const audioSection = this.elements.audioSection;
            this.log("reader_mode_toggle", {
                new_value: this.state.readerModeActive,
                text_len: text.length,
                has_audio_ready: Boolean(audioSection && !audioSection.classList.contains("hidden")),
            });
        });
        this.elements.qualityPreset?.addEventListener("change", (event) => {
            this.presets.apply(event.target.value);
            this.refreshPresetUI();
        });
        [this.elements.format, this.elements.sampleRate, this.elements.speed, this.elements.emotion, this.elements.style, this.elements.useSsml].forEach((el) =>
            el?.addEventListener(el.tagName === "INPUT" ? "input" : "change", () => {
                this.presets.markCustom();
                this.refreshPresetUI();
                this.syncPillsFromControls();
                this.syncSynthesisMetaSummary();
            }),
        );
        this.elements.text?.addEventListener("input", () => this.reader?.updatePreview());
        this.elements.text?.addEventListener("input", () => this.updateCharCount());
        this.elements.text?.addEventListener("input", () => this.syncMixedLanguagePayloadFromText());
        this.elements.text?.addEventListener("input", () => this.updateReaderEntryState());
        this.setupUploadHandlers();
        this.setupCancelHandler();
        this.setupConfirmModal();
        this.setupPartialSynthesisBadgeToggle();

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
        }, { capture: true });

        // Sprint 0.4: disabled-кнопка не получает click — ловим hit-test по области #synthesisBtn
        document.addEventListener("click", (e) => {
            const btn = this.elements.synthesisBtn;
            if (!btn || !btn.disabled) return;
            const r = btn.getBoundingClientRect();
            if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) return;
            const now = Date.now();
            if (now - this._lastDisabledSynthToastAt < 2000) return;
            this._lastDisabledSynthToastAt = now;
            btn.classList.add("synthesis-btn--shake");
            setTimeout(() => btn.classList.remove("synthesis-btn--shake"), 300);

            const text = (this.elements.text?.value || "").trim();
            const len = (this.elements.text?.value || "").length;
            let msg = "Действие недоступно";
            if (this.state.isProcessing) {
                msg = "Синтез уже выполняется, дождитесь завершения";
            } else if (!text) {
                msg = "Введите текст или загрузите файл";
            } else if (len > TEXT_MAX_LENGTH) {
                msg = `Текст превышает лимит в ${TEXT_MAX_LENGTH} символов`;
            } else if (this.state.mixedLanguagePayload && (!this.state.selectedVoiceRu || !this.state.selectedVoiceEn)) {
                msg = "Выберите голос для синтеза";
            } else if (!this.state.mixedLanguagePayload && !this.state.selectedVoice) {
                msg = "Выберите голос для синтеза";
            }
            this.notify.show(msg, "warning");
        }, true);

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
        const uploadBtn = document.querySelector("#uploadBtn");
        const fileInput = document.querySelector("#textFile");
        const textEl = this.elements.text || document.querySelector("#text");

        if (!uploadBtn || !fileInput || !textEl) return;

        const setUploadLoading = (on) => {
            uploadBtn.disabled = Boolean(on);
            uploadBtn.classList.toggle("upload-btn--loading", Boolean(on));
            uploadBtn.setAttribute("aria-busy", on ? "true" : "false");
        };

        const finishRead = () => {
            setUploadLoading(false);
        };

        uploadBtn.addEventListener("click", () => {
            if (uploadBtn.disabled) return;
            this.log("file_upload_attempt", {
                element_id: "uploadBtn",
                text_len: (textEl.value || "").length,
                ts: Date.now(),
            });
            fileInput.click();
        });

        fileInput.addEventListener("change", (e) => {
            const file = e.target?.files?.[0];
            if (!file) return;

            if (file.size > MAX_FILE_UPLOAD_BYTES) {
                this.notify?.show("Файл слишком большой (макс. 500 КБ)", "error");
                this.log("file_upload_rejected", {
                    name: file.name,
                    reason: "file_too_large",
                    size: file.size,
                    ts: Date.now(),
                });
                fileInput.value = "";
                return;
            }

            const ext = (file.name.split(".").pop() || "").toLowerCase();
            const allowed = ["txt", "srt", "ssml", "xml", "md"];
            if (!allowed.includes(ext)) {
                this.notify?.show("Неподдерживаемый формат (нужны .txt, .srt, .ssml, .xml, .md)", "warning");
                this.log("file_upload_rejected", {
                    name: file.name,
                    ext,
                    reason: "unsupported_extension",
                    ts: Date.now(),
                });
                fileInput.value = "";
                return;
            }

            setUploadLoading(true);
            textEl.classList.add("text-area--loading");
            textEl.value = "Загружаю файл…";

            const reader = new FileReader();
            reader.onload = (ev) => {
                try {
                    textEl.classList.remove("text-area--loading");
                    const content = typeof ev.target?.result === "string" ? ev.target.result : "";
                    textEl.value = content;
                    textEl.dispatchEvent(new Event("input", { bubbles: true }));
                    this.updateCharCount();
                    this.reader?.updatePreview?.();

                    const statusEl = document.getElementById("fileUploadStatus");
                    if (statusEl) statusEl.textContent = `Файл: ${file.name}`;
                    this.notify?.show(`Файл загружен: ${file.name}`, "success");

                    this.log("file_loaded", {
                        name: file.name,
                        size: file.size,
                        type: file.type || "text/plain",
                        text_len: content.length,
                        ts: Date.now(),
                    });
                } finally {
                    finishRead();
                }
            };
            reader.onerror = () => {
                textEl.classList.remove("text-area--loading");
                this.notify?.show("Не удалось прочитать файл", "error");
                this.log("file_load_error", {
                    name: file.name,
                    size: file.size,
                    ts: Date.now(),
                });
                finishRead();
            };

            reader.readAsText(file, "UTF-8");
            fileInput.value = "";
        });
    }

    updateCharCount() {
        const text = document.getElementById("text")?.value || "";
        const len = text.length;
        const max = TEXT_MAX_LENGTH;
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
            if (!this._charLimitWarned) {
                this._charLimitWarned = true;
                this.notify?.show(
                    `Текст длиннее лимита (${max} символов). Сократите текст или разбейте на части.`,
                    "warning",
                );
            }
        } else {
            this._charLimitWarned = false;
        }
        this.updateSynthesisHint();
        this.updateReaderEntryState();
        this.updateBatchFragmentCountUI();
    }

    /** Sprint S5 — UI пакетного режима (---) */
    syncBatchModeCheckboxFromState() {
        const cb = this.elements.batchModeCheckbox;
        if (cb) cb.checked = Boolean(this.state.batchMode);
    }

    applyBatchMode(enabled) {
        this.state.batchMode = Boolean(enabled);
        try {
            localStorage.setItem("pref_batch_mode", this.state.batchMode ? "1" : "0");
        } catch {
            /* ignore quota / private mode */
        }
        this.syncBatchModeCheckboxFromState();
        this.updateBatchFragmentCountUI();
        this.updateSynthesisHint();
    }

    updateBatchFragmentCountUI() {
        const wrap = this.elements.batchFragmentCountWrap;
        const countEl = this.elements.batchFragmentCount;
        if (!wrap || !countEl) return;
        if (!this.state.batchMode) {
            wrap.classList.add("hidden");
            wrap.setAttribute("hidden", "");
            return;
        }
        wrap.classList.remove("hidden");
        wrap.removeAttribute("hidden");
        const n = countBatchFragments(this.elements.text?.value || "");
        countEl.textContent = String(n);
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
        document.body.style.overflow = "hidden";

        const cancelBtn = document.getElementById("confirmCancelBtn");
        requestAnimationFrame(() => cancelBtn?.focus());

        const onKey = (ev) => {
            if (ev.key === "Escape") {
                ev.preventDefault();
                this.closeConfirmModal(false);
            }
        };
        document.addEventListener("keydown", onKey, true);
        this._confirmKeyHandler = onKey;

        return new Promise((resolve) => {
            this._confirmResolver = resolve;
        });
    }

    closeConfirmModal(confirmed) {
        const modal = document.getElementById("confirmModal");
        if (modal) modal.classList.add("hidden");
        document.body.style.overflow = "";
        if (this._confirmKeyHandler) {
            document.removeEventListener("keydown", this._confirmKeyHandler, true);
            this._confirmKeyHandler = null;
        }
        if (this._confirmResolver) {
            this._confirmResolver(Boolean(confirmed));
            this._confirmResolver = null;
        }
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
        const base =
            "synthesis-status-panel mt-4 rounded-xl border border-slate-700 bg-slate-900/60 p-3 text-sm";
        const idleEl = panel.querySelector(".status-idle");
        const procEl = panel.querySelector(".status-processing");
        const succEl = panel.querySelector(".status-success");
        const errEl = panel.querySelector(".status-error");
        const statusMessageEl = document.getElementById("statusMessage");

        const hideRows = () => {
            idleEl?.classList.add("hidden");
            procEl?.classList.add("hidden");
            succEl?.classList.add("hidden");
            errEl?.classList.add("hidden");
        };

        if (type === "idle") {
            clearTimeout(this._statusSuccessTimer);
            this._statusSuccessTimer = null;
            hideRows();
            panel.className = `hidden synthesis-status-panel-hidden ${base}`;
            panel.setAttribute("aria-hidden", "true");
            if (idleEl) idleEl.textContent = "Готово к синтезу";
            if (statusMessageEl) statusMessageEl.textContent = "";
            return;
        }

        panel.className = `status-panel ${base} status-${type}`;
        panel.removeAttribute("aria-hidden");
        hideRows();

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
    }

    onProcessingStart() {
        /* legacy — используйте setProcessing(true) */
        this.setProcessing(true);
    }

    onProcessingEnd() {
        if (!this.synthesisTelemetry.completed) {
            this.setStatus("idle", "Готово к синтезу");
        }
        this.updateSynthesisHint();
    }

    onSynthesisSuccess() {
        this.frontendHealth.lastSynthesisError = null;
        this.renderHealthIndicatorUI();
        clearTimeout(this._statusSuccessTimer);
        this.setStatus("success", "Готово!");
        this.updateSynthesisHint();
        this._statusSuccessTimer = setTimeout(() => this.setStatus("idle", ""), 2000);
    }

    onSynthesisError(humanMessage) {
        clearTimeout(this._statusSuccessTimer);
        this._statusSuccessTimer = null;
        this.frontendHealth.lastSynthesisError = {
            message: humanMessage,
            ts: new Date().toISOString(),
        };
        this.renderHealthIndicatorUI();
        this.setStatus("error", `Ошибка: ${humanMessage}`);
        this.updateSynthesisHint();
    }

    setupVisualChrome() {
        this.renderHealthIndicatorUI();
        window.addEventListener("online", () => this.renderHealthIndicatorUI());
        window.addEventListener("offline", () => this.renderHealthIndicatorUI());
        const mq = window.matchMedia("(max-width: 767px)");
        const syncPad = () => {
            document.body.classList.toggle("synthesis-sticky-pad", mq.matches);
        };
        syncPad();
        mq.addEventListener?.("change", syncPad);
    }

    /** D2.3 — подстрока пресета для подсказки синтеза */
    getSynthesisPresetSubline() {
        const presetId = this.elements.qualityPreset?.value || this.state.activePreset || "custom";
        const presetLabel = PRESET_LABELS[presetId] || presetId;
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
        if (this.state.isProcessing) {
            el.classList.add("synthesis-hint--processing");
            el.innerHTML =
                '<span class="synthesis-hint__line"><span class="synthesis-hint__spin" aria-hidden="true"></span>Синтез...</span>';
            return;
        }
        const text = (this.elements.text?.value || "").trim();
        const payload = this.state.mixedLanguagePayload;
        if (!text) {
            el.textContent = "Введите текст для начала";
            return;
        }
        if (payload && (!this.state.selectedVoiceRu || !this.state.selectedVoiceEn)) {
            el.textContent = "Выберите голос для русского и английского";
            return;
        }
        if (!payload && !this.state.selectedVoice) {
            el.textContent = "Выберите голос";
            return;
        }
        el.classList.add("synthesis-hint--ok");
        const batchMeta =
            this.state.batchMode && text
                ? ` · пакет: ${countBatchFragments(this.elements.text?.value || "")} фрагм.`
                : "";
        el.innerHTML = `<span class="synthesis-hint__line">Готово к синтезу</span><span class="synthesis-hint__meta">${this.getSynthesisPresetSubline()}${batchMeta}</span>`;
    }

    updateReaderEntryState() {
        const btn = this.elements.readerModeToggle;
        if (!btn) return;
        const hasText = Boolean((this.elements.text?.value || "").trim());
        btn.classList.toggle("reader-entry-card--disabled", !hasText);
        btn.setAttribute("aria-disabled", !hasText ? "true" : "false");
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

        this.renderVoices();

        localStorage.setItem("pref_language", language);

    }

    renderVoices() {
        this.ensureValidVoiceSelection();
        this.renderVoiceSelects();
        if (!this.state.selectedVoice) {
            this.state.selectedVoice = (voices[this.state.currentLanguage] || [])[0]?.id || null;
        }
        this.updateSynthesisHint();
    }

    renderVoiceSelects() {
        const ru = this.elements.voiceSelectRu;
        const en = this.elements.voiceSelectEn;
        if (!ru || !en) return;

        const renderOptions = (selectEl, list, selectedId) => {
            if (!selectEl) return;
            if (this.state.voicesLoading) {
                selectEl.innerHTML = '<option value="">Загрузка...</option>';
                selectEl.disabled = true;
                return;
            }
            if (!list?.length) {
                selectEl.innerHTML = '<option value="">Нет голосов</option>';
                selectEl.disabled = true;
                return;
            }
            selectEl.disabled = false;
            const label = this.state.voicesFallbackActive
                ? '<option value="" disabled>Голоса по умолчанию (сервер недоступен)</option>'
                : "";
            selectEl.innerHTML = label + list
                .map((v) => `<option value="${v.id}">${v.name}</option>`)
                .join("");
            const fallbackId = list[0]?.id || "";
            selectEl.value = selectedId && list.some((v) => v.id === selectedId) ? selectedId : fallbackId;
        };

        renderOptions(ru, voices["ru-RU"], this.state.selectedVoiceRu || this.state.selectedVoice);
        renderOptions(en, voices["en-US"], this.state.selectedVoiceEn);

        if (this.elements.headerEnToggle) {
            this.elements.headerEnToggle.checked = Boolean(this.state.mixedLanguageUI);
        }
        this.elements.voiceSelectEnWrap?.classList.toggle("hidden", !this.state.mixedLanguageUI);
    }

    selectVoice(id) {
        const previousVoice = this.state.selectedVoice;
        this.state.selectedVoice = id;
        this.log("voice_selected", {
            voice_id: id,
            lang: this.state.currentLanguage,
            mode: this.state.mixedLanguagePayload ? "mixed" : "single",
            ui_mixed: this.state.mixedLanguageUI,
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
            mode: this.state.mixedLanguagePayload ? "mixed" : "single",
            ui_mixed: this.state.mixedLanguageUI,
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
            mode: this.state.mixedLanguagePayload ? "mixed" : "single",
            ui_mixed: this.state.mixedLanguageUI,
            previous_voice: previousVoice,
        });
        localStorage.setItem("pref_voice_en", id);
        this.renderVoices();
    }

    syncMixedLanguagePayloadFromText() {
        const text = (this.elements.text?.value || "").trim();
        if (this.state.mixedLanguageUI) {
            this.state.mixedLanguagePayload = true;
        } else {
            this.state.mixedLanguagePayload = detectMixedLanguageContent(text);
        }
    }

    refreshPresetUI() {
        const id = this.elements.qualityPreset?.value || this.state.activePreset || "custom";
        const label = PRESET_LABELS[id] || id;
        if (this.elements.accordionPresetLabel) {
            this.elements.accordionPresetLabel.textContent = label;
        }
        this.syncAdvancedSummaryFromControls();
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
        this.syncSynthesisMetaSummary();
        this.updateSynthesisHint();
    }

    syncSynthesisMetaSummary() {
        const meta = document.getElementById("synthesisMetaSummary");
        if (!meta) return;
        const fmtRaw = this.elements.format?.value || "mp3";
        const fmt = fmtRaw === "oggopus" ? "OGG" : fmtRaw === "lpcm" ? "LPCM" : "MP3";
        const srRaw = this.elements.sampleRate?.value || "48000";
        const sr = srRaw === "48000" ? "48 kHz" : srRaw === "16000" ? "16 kHz" : "8 kHz";
        const speed = this.elements.speed?.value || "1.0";
        meta.textContent = `${fmt} · ${sr} · ${speed}x`;

        const qFmt = document.getElementById("quickFormat");
        const qSr = document.getElementById("quickSampleRate");
        if (qFmt) qFmt.value = fmtRaw;
        if (qSr) qSr.value = srRaw;
    }

    initQuickSettingsPopover() {
        const btn = document.getElementById("quickSettingsBtn");
        const pop = document.getElementById("quickSettingsPopover");
        const summaryBtn = document.getElementById("synthesisMetaSummary");
        const qFmt = document.getElementById("quickFormat");
        const qSr = document.getElementById("quickSampleRate");
        if (!btn || !pop) return;

        const setExpanded = (expanded) => {
            const v = expanded ? "true" : "false";
            btn.setAttribute("aria-expanded", v);
            summaryBtn?.setAttribute("aria-expanded", v);
        };

        const close = () => {
            pop.classList.add("hidden");
            setExpanded(false);
        };
        const open = (via = "header_button") => {
            pop.classList.remove("hidden");
            setExpanded(true);
            if (!sessionStorage.getItem(SS_TELEMETRY_QUICK_SETTINGS_FIRST)) {
                sessionStorage.setItem(SS_TELEMETRY_QUICK_SETTINGS_FIRST, "1");
                this.reportFrontendEvent({
                    event: "quick_settings_first_open",
                    severity: "info",
                    data: { via },
                });
            }
        };

        btn.addEventListener("click", (e) => {
            e.stopPropagation();
            if (pop.classList.contains("hidden")) open("header_button");
            else close();
        });
        summaryBtn?.addEventListener("click", () => {
            if (pop.classList.contains("hidden")) open("summary_strip");
            else close();
        });
        document.addEventListener("click", (e) => {
            if (pop.classList.contains("hidden")) return;
            const t = e.target;
            if (pop.contains(t) || btn.contains(t) || summaryBtn?.contains(t)) return;
            close();
        });
        document.addEventListener("keydown", (e) => {
            if (e.key === "Escape") close();
        });

        qFmt?.addEventListener("change", () => {
            if (this.elements.format) {
                this.elements.format.value = qFmt.value;
                this.elements.format.dispatchEvent(new Event("change", { bubbles: true }));
            }
        });
        qSr?.addEventListener("change", () => {
            if (this.elements.sampleRate) {
                this.elements.sampleRate.value = qSr.value;
                this.elements.sampleRate.dispatchEvent(new Event("change", { bubbles: true }));
            }
        });
    }

    initPillControls() {
        const pills = Array.from(document.querySelectorAll(".ssml-pill"));
        if (!pills.length) return;
        pills.forEach((pill) => {
            pill.addEventListener("click", () => {
                this.applyPillSelection(pill);
            });
        });
        this.syncPillsFromControls();
    }

    applyPillSelection(pill) {
        const group = pill.dataset.pillGroup;
        const value = pill.dataset.pillValue;
        if (!group || !value) return;

        if (group === "speed" && this.elements.speed) {
            this.elements.speed.value = value;
            this.elements.speed.dispatchEvent(new Event("input", { bubbles: true }));
        }

        if (group === "emotion" && this.elements.emotion) {
            this.elements.emotion.value = value;
            this.elements.emotion.dispatchEvent(new Event("change", { bubbles: true }));
        }

        if (group === "ssml") {
            const isActive = pill.classList.contains("is-active");
            pill.classList.toggle("is-active", !isActive);
            if (this.elements.useSsml) {
                const anySsmlActive = document.querySelectorAll('.ssml-pill[data-pill-group="ssml"].is-active').length > 0;
                this.elements.useSsml.checked = anySsmlActive;
                this.elements.useSsml.dispatchEvent(new Event("change", { bubbles: true }));
            }
            return;
        }

        this.syncPillsFromControls();
    }

    syncPillsFromControls() {
        const pills = Array.from(document.querySelectorAll(".ssml-pill"));
        if (!pills.length) return;

        const speedValue = this.elements.speed?.value || "1.0";
        const emotionValue = this.elements.emotion?.value || "neutral";

        pills.forEach((pill) => {
            const group = pill.dataset.pillGroup;
            const value = pill.dataset.pillValue;
            if (group === "speed") {
                pill.classList.toggle("is-active", value === speedValue);
            } else if (group === "emotion") {
                pill.classList.toggle("is-active", value === emotionValue);
            }
        });
    }

    notifyFrontendHealth(kind, data = {}) {
        const now = new Date().toISOString();
        if (kind === "ok") {
            this.frontendHealth.lastApi = {
                path: data.path,
                status: data.status,
                ok: true,
                at: now,
            };
        } else if (kind === "http_error") {
            this.frontendHealth.lastApi = {
                path: data.path,
                status: data.status,
                ok: false,
                at: now,
            };
        } else if (kind === "network") {
            this.frontendHealth.lastNetworkError = {
                path: data.path,
                message: data.message,
                at: now,
            };
        }
        this.renderHealthIndicatorUI();
    }

    renderHealthIndicatorUI() {
        const dot = document.getElementById("frontendHealthDot");
        const label = document.getElementById("frontendHealthLabel");
        if (!dot || !label) return;

        if (typeof navigator !== "undefined" && !navigator.onLine) {
            dot.className = "unified-status-badge__dot frontend-health-dot frontend-health-dot--offline";
            label.textContent = "Офлайн";
            return;
        }

        let level = "ok";
        if (this.frontendHealth.broken) {
            level = "error";
        } else if (this.frontendHealth.lastNetworkError) {
            const t = Date.parse(this.frontendHealth.lastNetworkError.at);
            if (Number.isFinite(t) && Date.now() - t < 120_000) level = "warn";
        } else if (this.frontendHealth.lastApi && this.frontendHealth.lastApi.ok === false) {
            level = this.frontendHealth.lastApi.status >= 500 ? "error" : "warn";
        } else if (this.frontendHealth.lastSynthesisError) {
            const t = Date.parse(this.frontendHealth.lastSynthesisError.ts);
            if (Number.isFinite(t) && Date.now() - t < 90_000) level = "warn";
        }

        const mod = Object.values(this.frontendHealth.modules || {}).some((s) => s !== "ok");
        if (mod) level = level === "ok" ? "warn" : level;

        dot.className = `unified-status-badge__dot frontend-health-dot frontend-health-dot--${level}`;
        if (level === "ok") {
            label.textContent = "Онлайн";
        } else if (level === "warn") {
            label.textContent = "Частично";
        } else {
            label.textContent = "Сервис недоступен";
        }
    }

    renderHealthDetails() {
        const apiLine = document.getElementById("healthApiLine");
        const authLine = document.getElementById("healthAuthLine");
        const errLine = document.getElementById("healthErrLine");
        const pingLine = document.getElementById("healthPingLine");
        const la = this.frontendHealth.lastApi;
        if (apiLine) {
            apiLine.textContent = la
                ? `${la.path || "?"} → ${la.status}${la.ok === false ? " (ошибка)" : ""}`
                : "—";
        }
        if (authLine) {
            authLine.textContent = this.frontendHealth.lastAuthHint || "—";
        }
        if (errLine) {
            const le = this.frontendHealth.lastError;
            const ne = this.frontendHealth.lastNetworkError;
            const se = this.frontendHealth.lastSynthesisError;
            const parts = [];
            if (ne) parts.push(`${ne.message || "сеть"} (${ne.path || "?"})`);
            if (le) parts.push(`${le.message || le.event}`);
            if (se) parts.push(`Синтез: ${se.message}`);
            errLine.textContent = parts.length ? parts.join(" · ") : "нет";
        }
        if (pingLine) {
            const p = this.frontendHealth.lastHealthPing;
            pingLine.textContent = p ? `${p.ok ? "ok" : "fail"} · ${p.at || ""}` : "—";
        }
    }

    setupFrontendHealthIndicator() {
        const btn = document.getElementById("frontendHealthBtn");
        const drop = document.getElementById("frontendHealthDropdown");
        if (!btn || !drop) return;
        btn.addEventListener("click", (e) => {
            e.stopPropagation();
            const willOpen = drop.classList.contains("hidden");
            drop.classList.toggle("hidden");
            btn.setAttribute("aria-expanded", willOpen ? "true" : "false");
            if (willOpen) this.renderHealthDetails();
        });
        document.addEventListener("click", (e) => {
            if (drop.classList.contains("hidden")) return;
            if (drop.contains(e.target) || btn.contains(e.target)) return;
            drop.classList.add("hidden");
            btn.setAttribute("aria-expanded", "false");
        });
        window.addEventListener("online", () => this.renderHealthIndicatorUI());
        window.addEventListener("offline", () => this.renderHealthIndicatorUI());
    }

    async pingApiHealth() {
        try {
            await api.getHealth();
            this.frontendHealth.lastHealthPing = { ok: true, at: new Date().toISOString() };
            if (!sessionStorage.getItem(SS_TELEMETRY_HEALTH_OK)) {
                sessionStorage.setItem(SS_TELEMETRY_HEALTH_OK, "1");
                this.reportFrontendEvent({
                    event: "health_check_ok",
                    severity: "info",
                    data: {},
                });
            }
            if (this._serverUnavailableToastShown) {
                this._serverUnavailableToastShown = false;
                this.notify?.show("Подключение восстановлено", "success");
            }
            try {
                const st = await api.getFrontendStatus();
                const fe = st?.frontend;
                if (fe && typeof fe.broken === "boolean") {
                    this.frontendHealth.lastAuthHint = fe.broken ? "диагностика: broken" : "ok";
                }
            } catch {
                this.frontendHealth.lastAuthHint = "—";
            }
        } catch {
            this.frontendHealth.lastHealthPing = { ok: false, at: new Date().toISOString() };
            if (!this._serverUnavailableToastShown) {
                this._serverUnavailableToastShown = true;
                this.notify?.show("Сервер недоступен", "error");
            }
        }
        this.renderHealthIndicatorUI();
    }

    applyMixedLanguageUI(enabled) {
        if (this.state.mixedLanguageUI === enabled) return;
        this.state.mixedLanguageUI = enabled;
        try {
            navigator.vibrate?.(10);
        } catch {
            /* ignore */
        }
        if (this.elements.mixedLanguageCheckbox) {
            this.elements.mixedLanguageCheckbox.checked = enabled;
        }
        if (this.elements.headerEnToggle) {
            this.elements.headerEnToggle.checked = enabled;
        }
        this.elements.voiceSelectEnWrap?.classList.toggle("hidden", !enabled);
        this.syncMixedLanguagePayloadFromText();
        const text = document.getElementById("text")?.value || "";
        this.log("mixed_mode_toggle", {
            ui_mixed: this.state.mixedLanguageUI,
            payload_mixed: this.state.mixedLanguagePayload,
            language: this.state.currentLanguage,
            voice_ru: this.state.selectedVoiceRu,
            voice_en: this.state.selectedVoiceEn,
            text_has_mixed_chars: /[a-zA-Z]/.test(text) && /[а-яА-Я]/.test(text),
        });
        this.notify.show(this.state.mixedLanguageUI ? "🌐 Смешанный режим (RU+EN)" : "Один язык в интерфейсе", "info");
        this.updateSynthesisHint();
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

    showAudioWaitingState() {
        const sec = this.elements.audioSection;
        const wait = document.getElementById("audioWaitingBlock");
        if (!sec) return;
        sec.classList.remove("hidden");
        sec.classList.add("block", "audio-section--waiting");
        wait?.classList.remove("hidden");
        if (this.elements.audioPlayer) this.elements.audioPlayer.classList.add("hidden");
    }

    refreshQuickRepeatUI() {
        const row = document.getElementById("quickRepeatRow");
        const btn = document.getElementById("quickRepeatBtn");
        const snap = quickActions.loadLastSynthesisSnapshot();
        if (!row || !btn || !snap) return;
        const preset = snap.preset || "custom";
        const sp = snap.speed || "1.0";
        btn.textContent = `🔄 Повторить: пресет ${preset} · ${sp}x`;
        row.classList.remove("hidden");
    }

    applyQuickRepeatSnapshot() {
        const snap = quickActions.loadLastSynthesisSnapshot();
        if (!snap) return;
        if (snap.preset && this.elements.qualityPreset) {
            this.elements.qualityPreset.value = snap.preset;
            this.presets?.apply(snap.preset);
        }
        if (snap.speed && this.elements.speed) this.elements.speed.value = snap.speed;
        if (snap.format && this.elements.format) this.elements.format.value = snap.format;
        if (snap.sampleRate && this.elements.sampleRate) this.elements.sampleRate.value = snap.sampleRate;
        if (snap.language) this.setLanguage(snap.language);
        if (snap.mixed) {
            if (this.elements.mixedLanguageCheckbox) this.elements.mixedLanguageCheckbox.checked = true;
            this.applyMixedLanguageUI(true);
        } else if (this.state.mixedLanguageUI) {
            if (this.elements.mixedLanguageCheckbox) this.elements.mixedLanguageCheckbox.checked = false;
            this.applyMixedLanguageUI(false);
        }
        if (snap.voiceRu) this.state.selectedVoiceRu = snap.voiceRu;
        if (snap.voiceEn) this.state.selectedVoiceEn = snap.voiceEn;
        if (snap.voice) this.state.selectedVoice = snap.voice;
        this.renderVoices();
        this.refreshPresetUI();
        this.elements.text?.focus();
        this.notify?.show("Настройки последнего синтеза применены", "info");
    }

    initSprint4Features() {
        try {
            installKeyboardShortcuts(this);
            installGlobalDragDrop(this);
        } catch (e) {
            console.warn("[Sprint4] shortcuts/dnd", e);
        }
        const hint = document.getElementById("synthesisShortcutHint");
        if (hint) hint.textContent = formatShortcut();
        document.getElementById("quickRepeatBtn")?.addEventListener("click", () => this.applyQuickRepeatSnapshot());
        document.getElementById("shareAudioBtn")?.addEventListener("click", () => this.shareLastAudio());
        document.getElementById("offlineBar")?.classList.toggle("is-visible", !navigator.onLine);
        window.addEventListener("online", () => {
            document.getElementById("offlineBar")?.classList.remove("is-visible");
            this.notify?.show("Подключение восстановлено", "success");
        });
        window.addEventListener("offline", () => {
            document.getElementById("offlineBar")?.classList.add("is-visible");
        });
        const savedSpeed = settingsPersistence.loadSetting("speed", null);
        if (savedSpeed && this.elements.speed) this.elements.speed.value = String(savedSpeed);
        ["speed", "format", "sampleRate"].forEach((key) => {
            const el = document.getElementById(key);
            el?.addEventListener("change", () => settingsPersistence.saveSetting(key, el.value));
        });
        window.restartMagnoliaOnboarding = () => {
            resetOnboarding();
            location.reload();
        };
        setTimeout(() => {
            try {
                startOnboardingFlow();
            } catch (e) {
                console.warn("[Sprint4] onboarding", e);
            }
        }, 900);
        this.refreshQuickRepeatUI();
    }

    shareLastAudio() {
        const blob = this.resources.lastAudioBlob;
        const name = this.resources.lastAudioFilename || "magnolia.mp3";
        if (!blob) {
            this.notify?.show("Нет аудио для отправки", "warning");
            return;
        }
        void tryWebShareFile(blob, name).then((ok) => {
            if (!ok) {
                void copyTextToClipboard(this.resources.currentAudioUrl || "").then((c) => {
                    this.notify?.show(c ? "Ссылка скопирована (если доступна)" : "Скачайте файл вручную", "info");
                });
            }
        });
    }

    async runBatchSynthesis() {
        if (!this.synthesis) return;
        const raw = (this.elements.text?.value || "").trim();
        const parts = splitBatchText(raw);
        if (parts.length < 2) {
            this.notify?.show("Нужно минимум 2 блока, разделённых строкой с ---", "warning");
            return;
        }
        const gate = this.validateBeforeSynthesis();
        if (gate && !gate.valid) {
            this.applyValidationFailure(gate);
            return;
        }
        if (typeof navigator !== "undefined" && !navigator.onLine) {
            this.notify?.show("Для синтеза нужно подключение к интернету", "warning");
            return;
        }
        this.onSynthesisTelemetryStart({ textLength: raw.length });
        this.synthesis.startProcessing();
        this.showAudioWaitingState();
        const n = parts.length;
        this.synthesis.showProgress(n);
        const batchController = this.synthesis.abortController();
        let lastBlob = null;
        let lastName = "batch.mp3";
        let batchHadPartial = false;
        let batchPartialMessage = "";
        try {
            for (let i = 0; i < parts.length; i += 1) {
                const idx = i + 1;
                this.synthesis.updateProgress(Math.min(95, Math.round((idx / n) * 90) + 5), `Пакет: фрагмент ${idx} / ${n}`, n);
                const fd = this.synthesis.buildFormData(parts[i]);
                const response = await api.synthesizePremium(fd, { signal: batchController.signal });
                lastBlob = await response.blob();
                const isPartial = (response.headers.get("x-partial") || "false").toLowerCase() === "true";
                if (isPartial) {
                    batchHadPartial = true;
                    const enc = response.headers.get("x-partial-message") || "";
                    if (enc) {
                        try {
                            batchPartialMessage = decodeURIComponent(enc);
                        } catch {
                            batchPartialMessage = enc;
                        }
                    }
                }
                const cd = response.headers.get("content-disposition");
                if (cd && cd.includes("filename")) {
                    const m = cd.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
                    if (m?.[1]) lastName = m[1].replace(/['"]/g, "") || lastName;
                } else {
                    lastName = `${String(idx).padStart(2, "0")}_batch.mp3`;
                }
                this.notify?.show(`Готово ${idx}/${n}`, "success");
            }
            if (lastBlob) {
                const url = URL.createObjectURL(lastBlob);
                this.resources.lastAudioBlob = lastBlob;
                this.resources.lastAudioFilename = lastName;
                this.synthesisTelemetry.completed = true;
                this.onSynthesisSuccess();
                quickActions.saveLastSynthesisSnapshot(this.state, this.elements);
                this.updatePartialSynthesisBadge(batchHadPartial, batchPartialMessage);
                this.playAudio(url, lastName, lastBlob.size);
            }
            this.synthesis.updateProgress(100, "Готово!", n);
        } catch (error) {
            const handler = createSynthesisErrorHandler(this);
            handler(error, { isAbort: error?.name === "AbortError" });
        } finally {
            this.synthesis.stopProcessing();
            this.onProcessingEnd();
            this.clearSynthesisStarted();
            this.synthesisTelemetry.startedAt = null;
            setTimeout(() => this.synthesis.hideProgress(), 2100);
            this.history?.loadAll();
        }
    }

    /** Sprint S3 — бейдж частичного синтеза у блока аудио */
    updatePartialSynthesisBadge(active, message = "") {
        const wrap = document.getElementById("partialSynthesisBadge");
        const details = document.getElementById("partialSynthesisDetails");
        const detailsText = document.getElementById("partialSynthesisDetailsText");
        const toggle = document.getElementById("partialSynthesisDetailsToggle");
        if (!wrap) return;

        if (!active) {
            wrap.classList.add("hidden");
            wrap.setAttribute("hidden", "");
            details?.classList.add("hidden");
            details?.setAttribute("hidden", "");
            toggle?.classList.add("hidden");
            toggle?.setAttribute("hidden", "");
            toggle?.setAttribute("aria-expanded", "false");
            if (detailsText) detailsText.textContent = "";
            return;
        }

        wrap.classList.remove("hidden");
        wrap.removeAttribute("hidden");
        const detailMsg = (message || "").trim();
        if (detailsText) {
            detailsText.textContent = detailMsg || "Сервер сообщил о частичном синтезе без деталей.";
        }
        if (toggle && details) {
            if (detailMsg) {
                toggle.classList.remove("hidden");
                toggle.removeAttribute("hidden");
            } else {
                toggle.classList.add("hidden");
                toggle.setAttribute("hidden", "");
            }
            details.classList.add("hidden");
            details.setAttribute("hidden", "");
            toggle.setAttribute("aria-expanded", "false");
        }
    }

    setupPartialSynthesisBadgeToggle() {
        document.getElementById("partialSynthesisDetailsToggle")?.addEventListener("click", (e) => {
            e.preventDefault();
            const details = document.getElementById("partialSynthesisDetails");
            const toggle = document.getElementById("partialSynthesisDetailsToggle");
            if (!details || !toggle || toggle.classList.contains("hidden")) return;
            const isOpen = !details.classList.contains("hidden");
            if (isOpen) {
                details.classList.add("hidden");
                details.setAttribute("hidden", "");
                toggle.setAttribute("aria-expanded", "false");
            } else {
                details.classList.remove("hidden");
                details.removeAttribute("hidden");
                toggle.setAttribute("aria-expanded", "true");
            }
        });
    }

    playAudio(url, filename = "audio_file", fileSize = null) {
        document.getElementById("audioWaitingBlock")?.classList.add("hidden");
        if (this.elements.audioPlayer) this.elements.audioPlayer.classList.remove("hidden");
        this.elements.audioSection?.classList.remove("audio-section--waiting");
        if (!this.elements.audioPlayer || !this.elements.audioSection) return;
        this.elements.audioPlayer.src = url;
        this.elements.audioPlayer.load();
        this.elements.audioFileName && (this.elements.audioFileName.textContent = filename);
        this.elements.audioDownloadBtn && (this.elements.audioDownloadBtn.href = url);
        this.elements.audioSection.classList.remove("hidden");
        this.elements.audioSection.classList.add("block");
        this.elements.audioSection.classList.remove("audio-reveal");
        void this.elements.audioSection.offsetWidth;
        this.elements.audioSection.classList.add("audio-reveal");
        if (fileSize && byId("audioFileSize")) byId("audioFileSize").textContent = `${Math.round(fileSize / 1024)} KB`;
        this.resources.currentAudioUrl = url;
        this.elements.audioPlayer.play().catch(() => null);
    }

    async cleanupFiles(days) {
        const confirmed = await this.openConfirmModal({
            title: "Удалить старые файлы?",
            message: `Будут удалены файлы старше ${days} дней. Действие необратимо.`,
            confirmText: "Удалить",
        });
        if (!confirmed) return;
        return this.history?.cleanupFiles(days, true);
    }

    async deleteAllFiles() {
        const confirmed = await this.openConfirmModal({
            title: "Удалить все аудиофайлы?",
            message: "Это действие нельзя отменить.",
            confirmText: "Удалить всё",
        });
        if (!confirmed) return;
        return this.history?.deleteAllFiles(true);
    }
    processPlainTextToReader() { return this.reader?.processPlainTextToReader(); }
}

if (!globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__) {
    window.app = new PremiumApp();
}
