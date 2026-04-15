import api from "./modules/api.js";
import NotificationCenter from "./modules/notifications.js";
import VoicePresets from "./modules/presets.js";
import ReaderModule from "./modules/reader.js";
import HistoryModule, { HISTORY_TEXT_KEY, HISTORY_VOICE_KEY } from "./modules/history.js";
import SynthesisModule from "./modules/synthesis.js";
import { installKeyboardShortcuts, formatShortcut } from "./modules/shortcuts.js";
import { installGlobalDragDrop } from "./modules/dragDrop.js";
import { installAppShell } from "./modules/appShell.js";
import { copyTextToClipboard, tryWebShareFile } from "./modules/shareUi.js";
import * as quickActions from "./modules/quickActions.js";
import * as settingsPersistence from "./modules/settingsPersistence.js";
import { createSynthesisErrorHandler } from "./modules/synthesisErrorRecovery.js";
import {
    getResultCardLanguageLabel,
    getResultCardVoiceLabel,
    updateResultCard as updateResultCardView,
    createResultCardManager,
} from "./modules/resultCard.js";
import {
    collectPreflightWarnings as collectPreflightWarningsView,
    renderPreflightPanel,
} from "./modules/preflight.js";
import {
    ensureValidVoiceSelection as ensureValidVoiceSelectionView,
    renderVoiceSelects as renderVoiceSelectsView,
} from "./modules/voicesUI.js";
import { createVoiceSelectionManager } from "./modules/voiceSelection.js";
import { createPreflightManager } from "./modules/preflightManager.js";
import BootSequence from "./core/BootSequence.js";
import eventBus from "./core/EventBus.js";
import EVENTS from "./core/Events.js";
import stateManager from "./core/StateManager.js";

const fallbackVoices = {
    "ru-RU": [
        { id: "alena", name: "Алёна", emoji: "👩", tier: "premium", roles: ["neutral", "good"], backup: false },
        { id: "dasha", name: "Даша", emoji: "👩", tier: "premium", roles: ["neutral", "cheerful", "friendly"], backup: false },
        { id: "kirill", name: "Кирилл", emoji: "👨", tier: "premium", roles: ["neutral", "strict", "cheerful"], backup: false },
        { id: "marina", name: "Марина", emoji: "👩", tier: "premium", roles: ["neutral", "whisper", "friendly"], backup: false },
        { id: "filipp", name: "Филипп", emoji: "👨", tier: "standard", roles: [], backup: true },
    ],
    "en-US": [
        { id: "john", name: "John", emoji: "👨", tier: "standard", roles: [], backup: false },
    ],
};
const FRONTEND_BUILD = "20260409-voicesfix1";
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

function isBootQuietActive() {
    return typeof window !== "undefined" && Number(window.__magnoliaBootQuietUntil || 0) > Date.now();
}

const BOOT_PROGRESS_STEPS = ["health", "voices", "files", "ready"];

const BOOT_PROGRESS_META = {
    health: { percent: 25, label: "Проверяем доступность API (health)..." },
    voices: { percent: 55, label: "Загружаем голоса (voices)..." },
    files: { percent: 80, label: "Синхронизируем файлы и историю..." },
    ready: { percent: 100, label: "Фронтенд готов к синтезу" },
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
        this.stateManager = stateManager;
        this.state = {
            currentLanguage: this.stateManager.get("currentLanguage") || "ru-RU",
            isOffline: typeof navigator === "undefined" ? false : !navigator.onLine,
            mixedLanguageUI: false,
            mixedLanguagePayload: false,
            readerModeActive: false,
            selectedVoice: null,
            selectedVoiceRu: this.stateManager.get("selectedVoiceRu") || "alena",
            selectedVoiceEn: this.stateManager.get("selectedVoiceEn") || "john",
            isProcessing: false,
            activePreset: "custom",
            isApplyingPreset: false,
            voicesLoading: true,
            voicesLoadError: false,
            voicesFallbackActive: false,
            voiceLoadAttempts: 0,
            lastSynthesisMeta: { ssmlEnabled: false, ssmlAuto: false },
            resultCardWarnings: { preflight: [], runtime: [] },
            /** Sprint P2.3 / S5 — пакет по разделителю --- */
        };
        this.stateManager.update({
            currentLanguage: this.state.currentLanguage,
            selectedVoiceRu: this.state.selectedVoiceRu,
            selectedVoiceEn: this.state.selectedVoiceEn,
        });
        /** Sprint S3.3 — принудительный сброс «залипшего» синтеза */
        this._processingSafetyTimer = null;
        /** Sprint L2 — автоскрытие зелёного статус-панели после успеха */
        this._statusSuccessTimer = null;
        /** Sprint 0.2 — однократное предупреждение о превышении лимита символов */
        this._charLimitWarned = false;
        /** Sprint 0.4 — дебаунс toast для disabled-клика по синтезу */
        this._lastDisabledSynthToastAt = 0;
        /** Sprint reliability — антишторм для rage_click */
        this._lastRageClickByElement = new Map();
        this.resources = {
            readerPlayer: null,
            currentAudioUrl: null,
            currentController: null,
            lastAudioBlob: null,
            lastAudioFilename: null,
            resultWaveform: null,
        };
        this.elements = {
            // === Форма синтеза ===
            ttsForm: byId("ttsForm"),
            text: byId("text"),
            synthesisBtn: byId("synthesisBtn"),
            statusMessage: byId("statusMessage"),
            bootProgress: byId("bootProgress"),
            bootProgressFill: byId("bootProgressFill"),
            bootProgressLabel: byId("bootProgressLabel"),
            bootProgressPercent: byId("bootProgressPercent"),

            // === Управление языком и режимами ===
            mixedLanguageCheckbox: byId("mixedLanguageCheckbox"),
            headerEnToggle: byId("headerEnToggle"),
            readerModeToggle: byId("readerModePopoverBtn"),

            // === Уведомления ===
            toastContainer: byId("toastContainer"),

            // === App shells ===
            appShell: byId("appShell"),
            onlineAppShell: byId("onlineAppShell"),
            offlineShell: byId("offlineShell"),
            offlineShellStatus: byId("offlineShellStatus"),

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
            audioFileSize: byId("audioFileSize"),
            audioDownloadBtn: byId("audioDownloadBtn"),
            resultShareBtn: byId("resultShareBtn"),
            resultDeleteBtn: byId("resultDeleteBtn"),
            resultWaveform: byId("resultWaveform"),
            resultTextPreview: byId("resultTextPreview"),
            resultStatusDot: byId("resultStatusDot"),
            resultCardStatus: byId("resultCardStatus"),
            resultCardVoice: byId("resultCardVoice"),
            resultCardLanguage: byId("resultCardLanguage"),
            resultCardFormat: byId("resultCardFormat"),
            resultCardMessage: byId("resultCardMessage"),
            resultCardWarnings: byId("resultCardWarnings"),
            resultCardWarningsList: byId("resultCardWarningsList"),
            resultOpenReaderBtn: byId("resultOpenReaderBtn"),
            preflightPanel: byId("preflightPanel"),
            preflightList: byId("preflightList"),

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
            this.history = new HistoryModule({
                api,
                stateManager: this.stateManager,
                elements: this.elements,
                notify: this.notify,
                onPlayFile: (url, name) => this.playAudio(url, name),
                onRetrySynthesis: async (item) => this.retrySynthesisFromHistory(item),
            });
        } catch (err) {
            console.error("[History] Init failed:", err);
            this.frontendHealth.modules.history = "failed";
        }
        try {
            this.voiceSelection = createVoiceSelectionManager(this, voices);
            this.resultCard = createResultCardManager(this, api, (opts) => this.openConfirmModal(opts));
            this.preflight = createPreflightManager(this, detectMixedLanguageContent, TEXT_MAX_LENGTH);
            this.stateManager.subscribe("selectedVoiceRu", ({ newValue }) => {
                this.state.selectedVoiceRu = newValue;
                this.renderVoiceSelects();
            });
            this.stateManager.subscribe("selectedVoiceEn", ({ newValue }) => {
                this.state.selectedVoiceEn = newValue;
                this.renderVoiceSelects();
            });
            this.stateManager.subscribe("currentLanguage", ({ newValue }) => {
                this.handleLanguageChange(newValue);
            });
            this.stateManager.subscribe("isProcessing", ({ newValue }) => {
                this.applyGlobalProcessingLock(Boolean(newValue));
            });
        } catch (err) {
            console.error("[VoiceSelection/ResultCard/Preflight] Init failed:", err);
        }
        try {
            this.synthesis = new SynthesisModule({
            api,
            state: this.state,
            stateManager: this.stateManager,
            elements: this.elements,
            notify: this.notify,
            reader: this.reader,
            resources: this.resources,
            validateBeforeSynthesis: () => this.validateBeforeSynthesis(),
            applyValidationFailure: (g) => this.applyValidationFailure(g),
            onSetProcessing: (v) => this.setProcessing(v),
            onSynthesisMeta: (meta) => {
                this.state.lastSynthesisMeta = {
                    ssmlEnabled: Boolean(meta?.ssmlEnabled),
                    ssmlAuto: Boolean(meta?.ssmlAuto),
                };
            },
            onSynthesisTelemetryStart: (d) => this.onSynthesisTelemetryStart(d),
            onSynthAudioWaiting: () => this.showAudioWaitingState(),
            onSynthesisErrorRecovery: createSynthesisErrorHandler(this),
            onPartialSynthesisUi: ({ active, message }) => {
                this.updatePartialSynthesisBadge(active, message);
            },
            onSynthesisRealtimeProgress: (progressPayload) => {
                this.resultCard?.updateRealtimeProgressCard?.(progressPayload);
            },
            onAudioReady: (payload) => {
                this.synthesisTelemetry.completed = true;
                this.onSynthesisSuccess();
                if (payload.blob) {
                    this.resources.lastAudioBlob = payload.blob;
                    this.resources.lastAudioFilename = payload.filename;
                }
                const fn = payload.filename || this.resources.lastAudioFilename;
                const displayFn = payload.displayFilename || fn;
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
                this.playAudio(payload.audioUrl, displayFn, payload.fileSize);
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
        this.setupSynthesisEventBindings();
        window.__magnoliaFrontendBuild = FRONTEND_BUILD;
        console.info(`[Magnolia Frontend] build=${FRONTEND_BUILD}`);
        this.appShell = installAppShell(this, this.elements, this.notify);
        this.reportAbandonedSynthesisIfAny();
        this.bindEvents();
        try {
            this.history?.bind();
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
        this.setStatus("processing", "Загрузка...");
        this.updateCharCount();
        this.syncMixedLanguagePayloadFromText();
        this.updateSynthesisHint();
        this.updateReaderEntryState();
        this.updatePreflightPanel();
        if (this.elements.mixedLanguageCheckbox) {
            this.elements.mixedLanguageCheckbox.checked = this.state.mixedLanguageUI;
        }
        this.refreshPresetUI();
        this.initPillControls();
        this.initQuickSettingsPopover();
        this.syncSynthesisMetaSummary();
        this.applyGlobalProcessingLock(Boolean(this.stateManager?.get("isProcessing")));
        this.setupFrontendHealthIndicator();
        window.__magnoliaBootQuietUntil = Date.now() + 6_000;
        this._bootWarmupTimer = setTimeout(async () => {
            await this.runBootSequence();
            this._healthPingInterval = setInterval(() => this.pingApiHealth(), 30_000);
        }, 400);
        this.initSprint4Features();
    }

    async runBootSequence() {
        if (this._bootSequencePromise) {
            return this._bootSequencePromise;
        }
        if (!this.bootSequence) {
            this.bootSequence = new BootSequence({ api });
        }
        this._bootSequencePromise = (async () => {
            await this.bootSequence.run(this);
        })().finally(() => {
            this._bootSequencePromise = null;
        });
        return this._bootSequencePromise;
    }

    setupSynthesisEventBindings() {
        if (this._synthesisEventBindingsReady) return;
        this._synthesisEventBindingsReady = true;

        eventBus.on(EVENTS.SYNTHESIS.START, (payload = {}) => {
            this.reportFrontendEvent({
                event: "synthesis_started",
                source: "browser",
                severity: "info",
                data: {
                    requestId: payload.requestId || null,
                    readerMode: Boolean(payload.readerMode),
                    textLength: payload.textLength || 0,
                },
            });
        });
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
        this.stateManager?.set("isProcessing", Boolean(value));
        if (value) {
            this.state.lastSynthesisMeta = { ssmlEnabled: false, ssmlAuto: false };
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
            btn.disabled = Boolean(p);
            btn.classList.toggle("processing", p);
            if (!p) {
                btn.textContent = "Синтезировать";
            }
        }
        if (cancelBtn) {
            cancelBtn.hidden = !p;
            cancelBtn.toggleAttribute("hidden", !p);
        }
        this.applyGlobalProcessingLock(Boolean(p));
        this.updateSynthesisHint();
    }

    applyGlobalProcessingLock(isProcessing) {
        const locked = Boolean(isProcessing);
        const controls = document.querySelectorAll(
            [
                "#synthesisBtn",
                "#resultDeleteBtn",
                ".cleanup-btn",
                "#uploadBtn",
                "[data-remove-key]",
                "[data-retry-key]",
                "[data-action='cleanup']",
                "[data-action='delete-all']",
                "[onclick*='cleanupFiles']",
                "[onclick*='deleteAllFiles']",
            ].join(",")
        );

        controls.forEach((control) => {
            if (control.id === "cancelBtn") return;
            if (control instanceof HTMLButtonElement) {
                control.disabled = locked;
            }
            control.setAttribute("aria-disabled", locked ? "true" : "false");
            control.classList.toggle("disabled", locked);
        });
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

    async loadVoices(options = {}) {
        const silent = Boolean(options?.silent);
        const bootQuiet = silent || isBootQuietActive();
        this.state.voicesLoading = true;
        this.state.voicesLoadError = false;
        this.state.voicesFallbackActive = false;
        const voiceErr = document.getElementById("voiceLoadError");
        if (voiceErr) voiceErr.classList.add("hidden");
        this.renderVoices();

        if (typeof navigator !== "undefined" && !navigator.onLine) {
            voices["ru-RU"] = fallbackVoices["ru-RU"];
            voices["en-US"] = fallbackVoices["en-US"];
            this.state.voicesLoading = false;
            this.state.voicesFallbackActive = true;
            this.frontendHealth.modules.voices = "offline";
            this.ensureValidVoiceSelection();
            this.renderVoices();
            return;
        }

        const VOICE_LOAD_MS = 10_000;
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), VOICE_LOAD_MS);

        try {
            const payload = await api.getVoices({ signal: controller.signal });
            clearTimeout(timeoutId);
            const definitions = payload?.voices || {};
            voices["ru-RU"] = (definitions["ru-RU"]?.voices || fallbackVoices["ru-RU"])
                .map((voice) => ({
                    id: voice.id,
                    name: voice.name || voice.id,
                    emoji: voice.gender === "male" ? "👨" : "👩",
                    tier: voice.tier || "standard",
                    roles: Array.isArray(voice.roles) ? voice.roles : [],
                    backup: Boolean(voice.backup),
                }));
            voices["en-US"] = (definitions["en-US"]?.voices || fallbackVoices["en-US"])
                .map((voice) => ({
                    id: voice.id,
                    name: voice.name || voice.id,
                    emoji: voice.gender === "male" ? "👨" : "👩",
                    tier: voice.tier || "standard",
                    roles: Array.isArray(voice.roles) ? voice.roles : [],
                    backup: Boolean(voice.backup),
                }));
            this.state.voiceLoadAttempts = 0;
            this.frontendHealth.modules.voices = "ok";
            window.__magnoliaVoicesState = {
                build: FRONTEND_BUILD,
                ruCount: voices["ru-RU"]?.length || 0,
                enCount: voices["en-US"]?.length || 0,
                loadedAt: new Date().toISOString(),
            };
            console.info(
                `[Magnolia Voices] build=${FRONTEND_BUILD} ru=${window.__magnoliaVoicesState.ruCount} en=${window.__magnoliaVoicesState.enCount}`,
            );
            this.logFrontend("info", "voices_loaded", "Voice definitions loaded", {
                ruCount: voices["ru-RU"]?.length || 0,
                enCount: voices["en-US"]?.length || 0,
            });
        } catch (err) {
            clearTimeout(timeoutId);
            this.state.voiceLoadAttempts = Number(this.state.voiceLoadAttempts || 0) + 1;
            if (bootQuiet) {
                this.applyFallbackVoices();
            } else {
                this.showVoiceLoadError(err);
                if (this.state.voiceLoadAttempts >= 2) {
                    this.applyFallbackVoices();
                } else {
                    voices["ru-RU"] = [];
                    voices["en-US"] = [];
                }
                this.logFrontend("warning", "voices_fallback", "Using fallback voices due to /voices error", {
                    reason: err?.message || String(err),
                    attempts: this.state.voiceLoadAttempts,
                });
            }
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
        voices["ru-RU"] = fallbackVoices["ru-RU"];
        voices["en-US"] = fallbackVoices["en-US"];
        this.state.voicesFallbackActive = true;
    }

    async retrySynthesisFromHistory(item) {
        const text = String(item?.textPreview || item?._textFromStorage || "").trim();
        if (!text) {
            this.notify?.show("Нет текста для повтора синтеза", "warning");
            return;
        }

        if (this.elements.text) {
            this.elements.text.value = text;
            this.updateCharCount();
        }

        const voiceRaw = String(item?.voiceLabel || item?._voiceFromStorage || "").trim();
        if (voiceRaw.includes("|")) {
            const [ruVoice, enVoice] = voiceRaw.split("|");
            this.applyMixedLanguageUI(true);
            if (ruVoice) this.selectVoiceRu(ruVoice, { render: false });
            if (enVoice) this.selectVoiceEn(enVoice, { render: false });
        } else if (voiceRaw) {
            this.applyMixedLanguageUI(false);
            this.selectVoice(voiceRaw, { render: false });
        }

        this.renderVoices();
        this.notify?.show("Запущен повторный синтез", "info");
        this.elements.ttsForm?.requestSubmit();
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
            this.updatePreflightPanel();
        });
        this.elements.headerEnToggle?.addEventListener("change", () => {
            this.applyMixedLanguageUI(Boolean(this.elements.headerEnToggle?.checked));
            this.updatePreflightPanel();
        });
        this.elements.voiceSelectRu?.addEventListener("change", (event) => {
            const voiceId = event?.target?.value;
            if (!voiceId) return;
            this.selectVoiceRu(voiceId, { render: false });
            if (!this.state.mixedLanguagePayload) {
                this.selectVoice(voiceId, { log: false, render: false });
            }
            this.renderVoices();
            this.updatePreflightPanel();
        });
        this.elements.voiceSelectEn?.addEventListener("change", (event) => {
            const voiceId = event?.target?.value;
            if (!voiceId) return;
            this.selectVoiceEn(voiceId, { render: false });
            if (!this.state.mixedLanguagePayload) {
                this.selectVoice(voiceId, { log: false, render: false });
            }
            this.renderVoices();
            this.updatePreflightPanel();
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
        this.elements.resultOpenReaderBtn?.addEventListener("click", () => {
            const text = (this.elements.text?.value || "").trim();
            if (!text) {
                this.notify.show("Сначала введите текст для режима чтения.", "info");
                return;
            }
            this.reader?.toggle();
        });
        this.elements.resultShareBtn?.addEventListener("click", () => {
            this.shareCurrentAudio();
        });
        this.elements.resultDeleteBtn?.addEventListener("click", () => {
            this.deleteCurrentAudio();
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
        this.elements.text?.addEventListener("input", () => this.updatePreflightPanel());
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
                const rageKey = [el.id || "", el.className || "", el.textContent?.trim().slice(0, 40) || ""].join("|");
                const lastTs = this._lastRageClickByElement.get(rageKey) || 0;
                if (now - lastTs < 3000) {
                    clickLog.length = 0;
                    return;
                }
                this._lastRageClickByElement.set(rageKey, now);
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
            if (typeof this.hideBootProgress === "function") {
                this.hideBootProgress();
            }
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

        if (type !== "processing" && typeof this.hideBootProgress === "function") {
            this.hideBootProgress();
        }
    }

    updateBootProgress(step) {
        const wrap = this.elements.bootProgress;
        const fill = this.elements.bootProgressFill;
        const label = this.elements.bootProgressLabel;
        const percentEl = this.elements.bootProgressPercent;
        if (!wrap || !fill || !label || !percentEl) return;

        const meta = BOOT_PROGRESS_META[step] || BOOT_PROGRESS_META.health;
        wrap.classList.remove("hidden");
        wrap.removeAttribute("aria-hidden");
        fill.style.width = `${meta.percent}%`;
        label.textContent = meta.label;
        percentEl.textContent = `${meta.percent}%`;

        const stepIndex = Math.max(0, BOOT_PROGRESS_STEPS.indexOf(step));
        wrap.querySelectorAll("[data-boot-step]").forEach((node) => {
            const nodeStep = node.getAttribute("data-boot-step");
            const nodeIndex = BOOT_PROGRESS_STEPS.indexOf(nodeStep);
            node.classList.toggle("is-active", nodeIndex === stepIndex);
            node.classList.toggle("is-done", nodeIndex >= 0 && nodeIndex < stepIndex);
        });
    }

    hideBootProgress() {
        const wrap = this.elements.bootProgress;
        if (!wrap) return;
        wrap.classList.add("hidden");
        wrap.setAttribute("aria-hidden", "true");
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
        if (typeof this.setResultRuntimeWarnings === "function") {
            this.setResultRuntimeWarnings([]);
        } else if (this.state?.resultCardWarnings) {
            this.state.resultCardWarnings.runtime = [];
        }
        this.renderHealthIndicatorUI();
        clearTimeout(this._statusSuccessTimer);
        this.setStatus("success", "Готово!");
        this.updateResultCard({
            status: "success",
            message: "Синтез завершён успешно",
        });
        this.updateSynthesisHint();
        this._statusSuccessTimer = setTimeout(() => this.setStatus("idle", ""), 2000);
    }

    onSynthesisError(humanMessage) {
        clearTimeout(this._statusSuccessTimer);
        this._statusSuccessTimer = null;
        if (typeof this.setResultRuntimeWarnings === "function") {
            this.setResultRuntimeWarnings([humanMessage]);
        } else if (this.state?.resultCardWarnings) {
            this.state.resultCardWarnings.runtime = [humanMessage];
        }
        this.frontendHealth.lastSynthesisError = {
            message: humanMessage,
            ts: new Date().toISOString(),
        };
        this.renderHealthIndicatorUI();
        this.setStatus("error", `Ошибка: ${humanMessage}`);
        this.updateResultCard({
            status: "error",
            message: humanMessage,
        });
        this.updateSynthesisHint();
    }

    getResultCardLanguageLabel() {
        return getResultCardLanguageLabel(this.state);
    }

    getResultCardVoiceLabel() {
        return getResultCardVoiceLabel(this.state);
    }

    updateResultCard({ status = "idle", message = "" } = {}) {
        return updateResultCardView(this.elements, this.state, { status, message });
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
        el.innerHTML = `<span class="synthesis-hint__line">Готово к синтезу</span><span class="synthesis-hint__meta">${this.getSynthesisPresetSubline()}</span>`;
    }

    updateReaderEntryState() {
        const btn = this.elements.readerModeToggle;
        if (!btn) return;
        const hasText = Boolean((this.elements.text?.value || "").trim());
        btn.classList.toggle("reader-entry-card--disabled", !hasText);
        btn.setAttribute("aria-disabled", !hasText ? "true" : "false");
    }

    collectPreflightWarnings() {
        return collectPreflightWarningsView({
            rawText: this.elements.text?.value || "",
            maxLength: TEXT_MAX_LENGTH,
            mixedLanguageUI: this.state.mixedLanguageUI,
            mixedLanguagePayload: this.state.mixedLanguagePayload,
            selectedVoiceRu: this.state.selectedVoiceRu,
            selectedVoiceEn: this.state.selectedVoiceEn,
            isOnline: typeof navigator === "undefined" ? true : navigator.onLine,
            detectMixedLanguageContent,
        });
    }

    setResultRuntimeWarnings(warnings = []) {
        if (this.resultCard?.setResultRuntimeWarnings) {
            return this.resultCard.setResultRuntimeWarnings(warnings);
        }
        if (!this.state.resultCardWarnings) {
            this.state.resultCardWarnings = { preflight: [], runtime: [] };
        }
        this.state.resultCardWarnings.runtime = (warnings || []).filter(Boolean);
        return null;
    }

    renderResultCardWarnings() {
        return this.resultCard?.renderResultCardWarnings?.();
    }

    updatePreflightPanel() {
        const warnings = this.collectPreflightWarnings();
        if (!this.state.resultCardWarnings) {
            this.state.resultCardWarnings = { preflight: [], runtime: [] };
        }
        this.state.resultCardWarnings.preflight = warnings;
        this.renderResultCardWarnings?.();
        renderPreflightPanel(this.elements.preflightPanel, this.elements.preflightList, warnings);
    }

    selectVoice(id, options) {
        return this.voiceSelection?.selectVoice(id, options);
    }
    selectVoiceRu(id, options) {
        return this.voiceSelection?.selectVoiceRu(id, options);
    }
    selectVoiceEn(id, options) {
        return this.voiceSelection?.selectVoiceEn(id, options);
    }

    ensureValidVoiceSelection() {
        return this.voiceSelection?.ensureValidVoiceSelection();
    }

    renderVoiceSelects() {
        if (this.voiceSelection?.renderVoiceSelects) {
            return this.voiceSelection.renderVoiceSelects();
        }
        const stateSnapshot = this.stateManager?.getAll?.() || this.state;
        return renderVoiceSelectsView(this.elements, stateSnapshot, voices);
    }

    renderVoices() {
        if (this.voiceSelection?.renderVoices) {
            return this.voiceSelection.renderVoices();
        }
        ensureValidVoiceSelectionView(this.state, voices);
        renderVoiceSelectsView(this.elements, this.state, voices);
        if (!this.state.selectedVoice) {
            this.state.selectedVoice = (voices[this.state.currentLanguage] || [])[0]?.id || null;
        }
        this.updateSynthesisHint?.();
        return null;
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
    }

    async pingApiHealth(options = {}) {
        const silent = Boolean(options?.silent);
        const skipStatus = Boolean(options?.skipStatus);
        if (typeof navigator !== "undefined" && !navigator.onLine) {
            this.frontendHealth.lastHealthPing = { ok: false, at: new Date().toISOString() };
            this.renderHealthIndicatorUI();
            return;
        }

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
            if (!skipStatus) {
                await this.refreshFrontendStatus({ silent });
            }
        } catch {
            this.frontendHealth.lastHealthPing = { ok: false, at: new Date().toISOString() };
            if (!silent && !this._serverUnavailableToastShown) {
                this._serverUnavailableToastShown = true;
                this.notify?.show("Сервер недоступен", "error");
            }
        }
        this.renderHealthIndicatorUI();
    }

    async refreshFrontendStatus(options = {}) {
        const silent = Boolean(options?.silent);
        try {
            const st = await api.getFrontendStatus({ silent });
            const fe = st?.frontend;
            if (fe && typeof fe.broken === "boolean") {
                this.frontendHealth.lastAuthHint = fe.broken ? "диагностика: broken" : "ok";
            }
        } catch {
            this.frontendHealth.lastAuthHint = "—";
        }
    }

    applyMixedLanguageUI(enabled) {
        if (this.state.mixedLanguageUI === enabled) return;
        this.state.mixedLanguageUI = enabled;
        this.stateManager.set("currentLanguage", enabled ? "en-US" : "ru-RU");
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

    handleLanguageChange(language) {
        const normalized = language === "en-US" ? "en-US" : "ru-RU";
        this.state.currentLanguage = normalized;
        this.renderVoiceSelects();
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

    async shareCurrentAudio() {
        if (!this.resources.currentAudioUrl) {
            this.notify?.show("Сначала создайте аудио", "info");
            return;
        }

        const title = "Magnolia TTS";
        const text = `Готовое аудио: ${this.elements.audioFileName?.textContent || "audio"}`;
        const filename = this.resources.lastAudioFilename || "audio.mp3";

        try {
            if (this.resources.lastAudioBlob && await tryWebShareFile(this.resources.lastAudioBlob, filename, title)) {
                this.notify?.show("Файл отправлен", "success");
                return;
            }
        } catch {
            /* continue to fallback */
        }

        try {
            if (navigator.share) {
                await navigator.share({ title, text, url: this.resources.currentAudioUrl });
                this.notify?.show("Ссылка отправлена", "success");
                return;
            }
        } catch {
            /* continue to fallback */
        }

        try {
            await copyTextToClipboard(this.resources.currentAudioUrl);
            this.notify?.show("Ссылка скопирована", "success");
        } catch {
            this.notify?.show("Поделиться не удалось", "warning");
        }
    }

    async deleteCurrentAudio() {
        if (this.state.isProcessing || this.stateManager?.get("isProcessing")) {
            this.notify?.show("Дождитесь завершения синтеза", "warning");
            return;
        }
        return this.resultCard?.deleteCurrentAudio();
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
        const savedSpeed = settingsPersistence.loadSetting("speed", null);
        if (savedSpeed && this.elements.speed) this.elements.speed.value = String(savedSpeed);
        ["speed", "format", "sampleRate"].forEach((key) => {
            const el = document.getElementById(key);
            el?.addEventListener("change", () => settingsPersistence.saveSetting(key, el.value));
        });
    }

    updatePartialSynthesisBadge(active, message = "") {
        if (this.resultCard?.updatePartialSynthesisBadge) {
            return this.resultCard.updatePartialSynthesisBadge(active, message);
        }
        const badge = document.getElementById("partialSynthesisBadge");
        if (!badge) return null;
        if (active) {
            badge.classList.remove("hidden");
            badge.removeAttribute("hidden");
            this.updateResultCard({ status: "partial", message: message || "Синтез частично завершен" });
        } else {
            badge.classList.add("hidden");
            badge.setAttribute("hidden", "");
        }
        return null;
    }

    setupPartialSynthesisBadgeToggle() {
        return this.resultCard?.setupPartialSynthesisBadgeToggle();
    }

    playAudio(url, filename = "audio_file", fileSize = null) {
        return this.resultCard?.playAudio(url, filename, fileSize);
    }

    async cleanupFiles(days) {
        if (this.state.isProcessing || this.stateManager?.get("isProcessing")) {
            this.notify?.show("Во время синтеза очистка недоступна", "warning");
            return;
        }
        const confirmed = await this.openConfirmModal({
            title: "Удалить старые файлы?",
            message: `Будут удалены файлы старше ${days} дней. Действие необратимо.`,
            confirmText: "Удалить",
        });
        if (!confirmed) return;
        return this.history?.cleanupFiles(days, true);
    }

    async deleteAllFiles() {
        if (this.state.isProcessing || this.stateManager?.get("isProcessing")) {
            this.notify?.show("Во время синтеза удаление недоступно", "warning");
            return;
        }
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
    const alreadyBooted = Boolean(window.app && window.app.__premiumAppInitialized);
    if (!alreadyBooted) {
        window.app = new PremiumApp();
        window.app.__premiumAppInitialized = true;
    }
}
