import {
    SESSION_ID_KEY,
    TELEMETRY_HEALTH_OK,
    TELEMETRY_QUICK_SETTINGS_FIRST,
} from "./constants/storageKeys.js";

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
import { installSynthesisSubmitBindings } from "./modules/synthesisBindings.js";
import { installVoiceBindings } from "./modules/voiceBindings.js";
import { installUiTrackingBindings } from "./modules/uiTrackingBindings.js";
import { installAppEventBindings } from "./modules/appEventBindings.js";
import BootSequence from "./core/BootSequence.js";
import SynthesisCoordinator from "./coordinators/SynthesisCoordinator.js";
import VoiceCoordinator from "./coordinators/VoiceCoordinator.js";
import HistoryCoordinator from "./coordinators/HistoryCoordinator.js";
import UICoordinator from "./coordinators/UICoordinator.js";
import eventBus from "./core/EventBus.js";
import EVENTS from "./core/Events.js";
import stateManager from "./core/StateManager.js";

const FRONTEND_BUILD = "20260409-voicesfix1";
/** Sprint S1.1/S1.2 — до ответа API показываем skeleton (пустые списки) */
let voices = { "ru-RU": [], "en-US": [] };
const byId = (id) => document.getElementById(id);

function ensureSessionId() {
    let id = localStorage.getItem(SESSION_ID_KEY);
    if (!id) {
        id = crypto.randomUUID
            ? crypto.randomUUID()
            : (Date.now().toString(36) + Math.random().toString(36).slice(2));
        localStorage.setItem(SESSION_ID_KEY, id);
    }
    return id;
}
const SESSION_ID = ensureSessionId();

/** D1 telemetry — флаги в sessionStorage (без текста пользователя). */
const SS_TELEMETRY_HEALTH_OK = TELEMETRY_HEALTH_OK;
const SS_TELEMETRY_QUICK_SETTINGS_FIRST = TELEMETRY_QUICK_SETTINGS_FIRST;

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
        this.stateManager = stateManager || window.stateManager || this._createDummyStateManager();
        const sm = this.stateManager;
        const initialState = {
            currentLanguage: sm?.get?.("currentLanguage") || "ru-RU",
            isOffline: typeof navigator === "undefined" ? false : !navigator.onLine,
            mixedLanguageUI: false,
            mixedLanguagePayload: false,
            readerModeActive: false,
            selectedVoice: null,
            selectedVoiceRu: sm?.get?.("selectedVoiceRu") || "marina",
            selectedVoiceEn: sm?.get?.("selectedVoiceEn") || "john",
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
        if (sm?.update) {
            sm.update(initialState);
        }
        this.state = new Proxy(
            {},
            {
                get: (_, key) => this.safeGetState(String(key), initialState[String(key)]),
                set: (_, key, value) => {
                    this.safeSetState(String(key), value);
                    return true;
                },
            }
        );
        this.eventBus = eventBus;
        this.synthesisCoordinator = null;
        this.voiceCoordinator = null;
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
            synthesisBtnSpinner: byId("synthesisBtnSpinner"),
            synthesisBtnLabel: byId("synthesisBtnLabel"),
            synthesisRetryBtn: byId("synthesisRetryBtn"),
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
                this.stateManager.set("selectedVoiceRu", newValue);
                this.voiceCoordinator?.renderVoiceSelects?.() ?? this.renderVoiceSelects();
            });
            this.stateManager.subscribe("selectedVoiceEn", ({ newValue }) => {
                this.stateManager.set("selectedVoiceEn", newValue);
                this.voiceCoordinator?.renderVoiceSelects?.() ?? this.renderVoiceSelects();
            });
            this.stateManager.subscribe("currentLanguage", ({ newValue }) => {
                this.handleLanguageChange(newValue);
            });
            this.stateManager.subscribe("isProcessing", ({ newValue }) => {
                this.applyGlobalProcessingLock(Boolean(newValue));
            });
            // Initialize VoiceCoordinator
            this.voiceCoordinator = new VoiceCoordinator({
                stateManager: this.stateManager,
                eventBus: this.eventBus,
                elements: this.elements,
                api,
                voiceManager: null, // Not used in current architecture
                voiceSelection: this.voiceSelection,
                notify: this.notify,
                logFrontend: (level, event, msg, data) => this.logFrontend(level, event, msg, data),
                frontendHealth: this.frontendHealth,
                voicesRef: voices,
                app: this,
            });
        } catch (err) {
            console.error("[VoiceSelection/ResultCard/Preflight/VoiceCoordinator] Init failed:", err);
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
            onSetProcessing: (v) => this.synthesisCoordinator?.setProcessing(v) ?? this.setProcessing(v),
            onSynthesisMeta: (meta) => {
                this.stateManager.set("lastSynthesisMeta", {
                    ssmlEnabled: Boolean(meta?.ssmlEnabled),
                    ssmlAuto: Boolean(meta?.ssmlAuto),
                });
            },
            onSynthesisTelemetryStart: (d) => this.onSynthesisTelemetryStart(d),
            onSynthAudioWaiting: () => this.showAudioWaitingState(),
            onSynthesisErrorRecovery: createSynthesisErrorHandler(this),
            onPartialSynthesisUi: ({ active, message }) => {
                if (this.synthesisCoordinator) {
                    this.synthesisCoordinator.handlePartialSynthesisUi({ active, message });
                } else {
                    this.updatePartialSynthesisBadge(active, message);
                }
            },
            onSynthesisRealtimeProgress: (progressPayload) => {
                this.resultCard?.updateRealtimeProgressCard?.(progressPayload);
            },
            onAudioReady: (payload) => {
                this.synthesisTelemetry.completed = true;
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
                            this.stateManager.get("mixedLanguagePayload") || this.stateManager.get("mixedLanguageUI")
                                ? `${this.stateManager.get("selectedVoiceRu") || ""}|${this.stateManager.get("selectedVoiceEn") || ""}`
                                : this.stateManager.get("selectedVoice") || "";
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
                        language: this.synthesisTelemetry.language || this.stateManager.get("currentLanguage"),
                        partial: Boolean(payload.partial),
                    },
                });
            },
            onDone: () => {
                if (this.synthesisCoordinator) {
                    this.synthesisCoordinator.handleSynthesisDone();
                    return;
                }
                this.onProcessingEnd();
                this.clearSynthesisStarted();
                this.synthesisTelemetry.startedAt = null;
                this.history?.loadAll();
            },
            });
            this.synthesisCoordinator = new SynthesisCoordinator({
                stateManager: this.stateManager,
                eventBus: this.eventBus,
                notify: this.notify,
                elements: this.elements,
                resources: this.resources,
                synthesisTelemetry: this.synthesisTelemetry,
                frontendHealth: this.frontendHealth,
                synthesisModule: this.synthesis,
                updateSynthesisButtonState: () => this.updateSynthesisButtonState(),
                setStatus: (type, message) => this.setStatus(type, message),
                updateSynthesisHint: () => this.updateSynthesisHint(),
                updateResultCard: (payload) => this.updateResultCard(payload),
                setResultRuntimeWarnings: (warnings) => this.setResultRuntimeWarnings(warnings),
                safeGetState: (key, defaultValue) => this.safeGetState(key, defaultValue),
                safeSetState: (key, value) => this.safeSetState(key, value),
                renderHealthIndicatorUI: () => this.renderHealthIndicatorUI(),
                updatePartialSynthesisBadge: (active, message) =>
                    this.updatePartialSynthesisBadge(active, message),
                clearSynthesisStarted: () => this.clearSynthesisStarted(),
                reportFrontendEvent: (payload) => this.reportFrontendEvent(payload),
                history: this.history,
                updateCharCount: () => this.updateCharCount(),
            });
        } catch (err) {
            console.error("[Synthesis] Init failed:", err);
            this.frontendHealth.modules.synthesis = "failed";
            this.notify?.show("Модуль синтеза не инициализирован", "error");
        }

        // Initialize HistoryCoordinator and UICoordinator
        this.historyCoordinator = new HistoryCoordinator({
            stateManager: this.stateManager,
            notify: this.notify,
            historyModule: this.history,
            api,
        });
        this.uiCoordinator = new UICoordinator({
            stateManager: this.stateManager,
            notify: this.notify,
            elements: this.elements,
            resultCard: this.resultCard,
            preflight: this.preflight,
            api,
            reader: this.reader,
            frontendHealth: this.frontendHealth,
            app: this,
        });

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
            this.elements.mixedLanguageCheckbox.checked = this.stateManager.get("mixedLanguageUI");
        }
        this.refreshPresetUI();
        // Inline initPillControls + initQuickSettingsPopover (были только здесь)
        this.syncPillsFromControls();
        this.initQuickSettingsPopoverInline();   // временное имя, потом уберём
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

    safeGetState(key, defaultValue = null) {
        const value = this.stateManager?.get?.(key);
        return value == null ? defaultValue : value;
    }

    safeSetState(key, value) {
        this.stateManager?.set?.(key, value);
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
        const mixedPayload = this.stateManager.get("mixedLanguagePayload") ?? this.stateManager.get("mixedLanguageMode");
        if (mixedPayload && (!this.stateManager.get("selectedVoiceRu") || !this.stateManager.get("selectedVoiceEn"))) {
            errors.push({ field: "voice", message: "Выберите голос для русского и для английского." });
        }
        if (!mixedPayload && !this.stateManager.get("selectedVoice")) {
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
        this.synthesisTelemetry.language = this.stateManager.get("currentLanguage");
        this.synthesisTelemetry.completed = false;
        this.reportFrontendEvent({
            event: "synthesis_started",
            severity: "info",
            data: {
                length: data.textLength || 0,
                language: this.stateManager.get("currentLanguage"),
            },
        });
    }

    /** Sprint S3.3 */
    setProcessing(value) {
        if (this.synthesisCoordinator?.setProcessing) {
            return this.synthesisCoordinator.setProcessing(value);
        }
        this.stateManager.set("isProcessing", Boolean(value));
        if (value) {
            this.stateManager.set("lastSynthesisMeta", { ssmlEnabled: false, ssmlAuto: false });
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
        const p = this.stateManager.get("isProcessing");
        const btn = this.elements.synthesisBtn;
        const spinner = this.elements.synthesisBtnSpinner;
        const label = this.elements.synthesisBtnLabel;
        const cancelBtn = document.getElementById("cancelBtn");
        if (btn) {
            btn.disabled = Boolean(p);
            btn.classList.toggle("processing", p);
            btn.setAttribute("aria-busy", p ? "true" : "false");
        }
        spinner?.classList.toggle("hidden", !p);
        if (label) label.textContent = p ? "Синтез..." : "Синтезировать";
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
        // Delegate to coordinator if available (normal runtime), otherwise use built-in implementation (tests)
        if (this.voiceCoordinator) {
            return this.voiceCoordinator.loadVoices(options);
        }

        // Built-in implementation for tests and fallback
        const silent = Boolean(options?.silent);
        const bootQuiet = silent || isBootQuietActive();
        const getState = (key, defaultValue = null) => {
            if (typeof this.safeGetState === "function") {
                return this.safeGetState(key, defaultValue);
            }
            const value = this.stateManager?.get?.(key);
            const fallback = this.state?.[key];
            const resolved = value == null ? fallback : value;
            return resolved == null ? defaultValue : resolved;
        };
        const setState = (key, value) => {
            if (typeof this.safeSetState === "function") {
                this.safeSetState(key, value);
                return;
            }
            if (this.stateManager?.set) {
                this.stateManager.set(key, value);
            }
            if (this.state && typeof this.state === "object") {
                this.state[key] = value;
            }
        };
        setState("voicesLoading", true);
        setState("voicesLoadError", false);
        setState("voicesFallbackActive", false);
        const voiceErr = document.getElementById("voiceLoadError");
        if (voiceErr) voiceErr.classList.add("hidden");
        this.renderVoices();

        if (typeof navigator !== "undefined" && !navigator.onLine) {
            // Use fallback inline instead of calling this.applyFallbackVoices
            if (voices) {
                voices["ru-RU"] = [
                    { id: "marina", name: "Марина", emoji: "👩", tier: "premium", roles: ["friendly", "cheerful", "oratory", "neutral", "whisper"], backup: false },
                    { id: "alena", name: "Алёна", emoji: "👩", tier: "premium", roles: ["neutral", "good"], backup: false },
                    { id: "dasha", name: "Даша", emoji: "👩", tier: "premium", roles: ["neutral", "cheerful", "friendly"], backup: false },
                    { id: "kirill", name: "Кирилл", emoji: "👨", tier: "premium", roles: ["neutral", "strict", "cheerful"], backup: false },
                    { id: "filipp", name: "Филипп", emoji: "👨", tier: "standard", roles: [], backup: true },
                ];
                voices["en-US"] = [
                    { id: "john", name: "John", emoji: "👨", tier: "standard", roles: [], backup: false },
                ];
            }
            setState("voicesLoading", false);
            setState("voicesFallbackActive", true);
            if (this.frontendHealth) this.frontendHealth.modules.voices = "offline";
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

            const fallbackVoicesRu = [
                { id: "marina", name: "Марина", emoji: "👩", tier: "premium", roles: ["friendly", "cheerful", "oratory", "neutral", "whisper"], backup: false },
                { id: "alena", name: "Алёна", emoji: "👩", tier: "premium", roles: ["neutral", "good"], backup: false },
                { id: "dasha", name: "Даша", emoji: "👩", tier: "premium", roles: ["neutral", "cheerful", "friendly"], backup: false },
                { id: "kirill", name: "Кирилл", emoji: "👨", tier: "premium", roles: ["neutral", "strict", "cheerful"], backup: false },
                { id: "filipp", name: "Филипп", emoji: "👨", tier: "standard", roles: [], backup: true },
            ];
            const fallbackVoicesEn = [
                { id: "john", name: "John", emoji: "👨", tier: "standard", roles: [], backup: false },
            ];

            if (voices) {
                voices["ru-RU"] = (definitions["ru-RU"]?.voices || fallbackVoicesRu)
                    .map((voice) => ({
                        id: voice.id,
                        name: voice.name || voice.id,
                        emoji: voice.gender === "male" ? "👨" : "👩",
                        tier: voice.tier || "standard",
                        roles: Array.isArray(voice.roles) ? voice.roles : [],
                        backup: Boolean(voice.backup),
                    }));
                voices["en-US"] = (definitions["en-US"]?.voices || fallbackVoicesEn)
                    .map((voice) => ({
                        id: voice.id,
                        name: voice.name || voice.id,
                        emoji: voice.gender === "male" ? "👨" : "👩",
                        tier: voice.tier || "standard",
                        roles: Array.isArray(voice.roles) ? voice.roles : [],
                        backup: Boolean(voice.backup),
                    }));
            }

            setState("voiceLoadAttempts", 0);
            if (this.frontendHealth) this.frontendHealth.modules.voices = "ok";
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
            const attempts = Number(getState("voiceLoadAttempts", 0) || 0) + 1;
            setState("voiceLoadAttempts", attempts);

            if (bootQuiet) {
                this.applyFallbackVoices();
            } else {
                this.showVoiceLoadError(err);
                if (attempts >= 2) {
                    this.applyFallbackVoices();
                } else {
                    voices["ru-RU"] = [];
                    voices["en-US"] = [];
                }
                this.logFrontend("warning", "voices_fallback", "Using fallback voices due to /voices error", {
                    reason: err?.message || String(err),
                    attempts,
                });
            }
            if (this.frontendHealth) this.frontendHealth.modules.voices = "degraded";
        } finally {
            setState("voicesLoading", false);
            this.ensureValidVoiceSelection();
            this.renderVoices();
        }
    }

    showVoiceLoadError(error) {
        if (this.voiceCoordinator) {
            return this.voiceCoordinator.showVoiceLoadError(error);
        }

        // Built-in implementation for tests and fallback
        const getState = (key, defaultValue = null) => {
            if (typeof this.safeGetState === "function") {
                return this.safeGetState(key, defaultValue);
            }
            const value = this.stateManager?.get?.(key);
            const fallback = this.state?.[key];
            const resolved = value == null ? fallback : value;
            return resolved == null ? defaultValue : resolved;
        };
        const setState = (key, value) => {
            if (typeof this.safeSetState === "function") {
                this.safeSetState(key, value);
                return;
            }
            if (this.stateManager?.set) {
                this.stateManager.set(key, value);
            }
            if (this.state && typeof this.state === "object") {
                this.state[key] = value;
            }
        };
        setState("voicesLoadError", true);
        const voiceErr = document.getElementById("voiceLoadError");
        const retryBtn = document.getElementById("retryVoicesBtn");
        const attempts = getState("voiceLoadAttempts", 0);
        if (voiceErr) {
            const text =
                attempts >= 2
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
        if (this.voiceCoordinator) {
            return this.voiceCoordinator.applyFallbackVoices();
        }

        // Built-in implementation for tests and fallback
        if (voices) {
            voices["ru-RU"] = [
                { id: "marina", name: "Марина", emoji: "👩", tier: "premium", roles: ["friendly", "cheerful", "oratory", "neutral", "whisper"], backup: false },
                { id: "alena", name: "Алёна", emoji: "👩", tier: "premium", roles: ["neutral", "good"], backup: false },
                { id: "dasha", name: "Даша", emoji: "👩", tier: "premium", roles: ["neutral", "cheerful", "friendly"], backup: false },
                { id: "kirill", name: "Кирилл", emoji: "👨", tier: "premium", roles: ["neutral", "strict", "cheerful"], backup: false },
                { id: "filipp", name: "Филипп", emoji: "👨", tier: "standard", roles: [], backup: true },
            ];
            voices["en-US"] = [
                { id: "john", name: "John", emoji: "👨", tier: "standard", roles: [], backup: false },
            ];
        }
        if (typeof this.safeSetState === "function") {
            this.safeSetState("voicesFallbackActive", true);
            return;
        }
        if (this.stateManager?.set) {
            this.stateManager.set("voicesFallbackActive", true);
        }
        const stateObject = this["state"];
        if (stateObject && typeof stateObject === "object") {
            stateObject["voicesFallbackActive"] = true;
        }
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
        this.synthesisCoordinator?.startSynthesis();
    }

    synthesizeText(text, options = {}) {
        return this.synthesisCoordinator?.startSynthesis(text, options);
    }

    bindEvents() {
        installSynthesisSubmitBindings(this);
        installVoiceBindings(this);
        installAppEventBindings(this);
        this.setupUploadHandlers();
        this.setupCancelHandler();
        this.setupConfirmModal();
        this.setupPartialSynthesisBadgeToggle();

        installUiTrackingBindings(this);

        this.elements.synthesisRetryBtn?.addEventListener("click", () => {
            if (this.stateManager.get("isProcessing")) return;
            this.synthesisCoordinator?.startSynthesis();
        });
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
            if (this.stateManager.get("isProcessing") && controller) {
                controller.abort();
                this.log("synthesis_cancelled_by_user", { ts: Date.now() });
            }
        });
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
            clearTimeout(this._statusSuccessTimer);
            this._statusSuccessTimer = null;
            hideRows();
            panel.className = `hidden synthesis-status-panel-hidden ${base}`;
            panel.setAttribute("aria-hidden", "true");
            if (typeof this.hideBootProgress === "function") {
                this.hideBootProgress();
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
        if (this.synthesisCoordinator?.onProcessingEnd) {
            return this.synthesisCoordinator.onProcessingEnd();
        }
        if (!this.synthesisTelemetry.completed) {
            this.setStatus("idle", "Готово к синтезу");
        }
        this.updateSynthesisHint();
    }

    onSynthesisSuccess() {
        if (this.synthesisCoordinator?.onSynthesisSuccess) {
            return this.synthesisCoordinator.onSynthesisSuccess();
        }
        this.frontendHealth.lastSynthesisError = null;

        // ← важная строка для теста
        this.resultCard?.setResultRuntimeWarnings?.([]);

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
        if (this.synthesisCoordinator?.onSynthesisError) {
            return this.synthesisCoordinator.onSynthesisError(humanMessage);
        }
        const getState = (key, defaultValue = null) => {
            if (typeof this.safeGetState === "function") {
                return this.safeGetState(key, defaultValue);
            }
            const value = this.stateManager?.get?.(key);
            const fallback = this.state?.[key];
            const resolved = value == null ? fallback : value;
            return resolved == null ? defaultValue : resolved;
        };
        const setState = (key, value) => {
            if (typeof this.safeSetState === "function") {
                this.safeSetState(key, value);
                return;
            }
            if (this.stateManager?.set) {
                this.stateManager.set(key, value);
            }
            if (this.state && typeof this.state === "object") {
                this.state[key] = value;
            }
        };
        clearTimeout(this._statusSuccessTimer);
        this._statusSuccessTimer = null;
        if (typeof this.setResultRuntimeWarnings === "function") {
            this.setResultRuntimeWarnings([humanMessage]);
        } else {
            const existing = getState("resultCardWarnings", {
                preflight: [],
                runtime: [],
            });
            setState("resultCardWarnings", {
                ...existing,
                runtime: [humanMessage],
            });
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
        // Делегируем модулю resultCard если доступен, иначе используем прямое обновление (для тестов)
        if (this.resultCard?.updateResultCard) {
            return this.resultCard.updateResultCard({ status, message });
        }
        return updateResultCardView(this.elements, this.state, { status, message });
    }

    /** D2.3 — подстрока пресета для подсказки синтеза */
    getSynthesisPresetSubline() {
        const presetId = this.elements.qualityPreset?.value || this.stateManager.get("activePreset") || "custom";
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

    updateReaderEntryState() {
        const btn = this.elements.readerModeToggle;
        if (!btn) return;
        const hasText = Boolean((this.elements.text?.value || "").trim());
        btn.classList.toggle("reader-entry-card--disabled", !hasText);
        btn.setAttribute("aria-disabled", !hasText ? "true" : "false");
    }

    collectPreflightWarnings() {
        const getState = (key, defaultValue = null) => {
            if (typeof this.safeGetState === "function") {
                return this.safeGetState(key, defaultValue);
            }
            const value = this.stateManager?.get?.(key);
            const fallback = this.state?.[key];
            const resolved = value == null ? fallback : value;
            return resolved == null ? defaultValue : resolved;
        };
        return collectPreflightWarningsView({
            rawText: this.elements.text?.value || "",
            maxLength: TEXT_MAX_LENGTH,
            mixedLanguageUI: getState("mixedLanguageUI", false),
            mixedLanguagePayload: getState("mixedLanguagePayload", false),
            selectedVoiceRu: getState("selectedVoiceRu", null),
            selectedVoiceEn: getState("selectedVoiceEn", null),
            isOnline: typeof navigator === "undefined" ? true : navigator.onLine,
            detectMixedLanguageContent,
        });
    }

    setResultRuntimeWarnings(warnings = []) {
        // Делегируем полностью модулю resultCard
        if (this.resultCard?.setResultRuntimeWarnings) {
            return this.resultCard.setResultRuntimeWarnings(warnings);
        }
        
        // fallback для старых тестов и совместимости
        const getState = (key, defaultValue = null) => {
            if (typeof this.safeGetState === "function") {
                return this.safeGetState(key, defaultValue);
            }
            const value = this.stateManager?.get?.(key);
            const fallback = this.state?.[key];
            const resolved = value == null ? fallback : value;
            return resolved == null ? defaultValue : resolved;
        };
        const setState = (key, value) => {
            if (typeof this.safeSetState === "function") {
                this.safeSetState(key, value);
                return;
            }
            if (this.stateManager?.set) {
                this.stateManager.set(key, value);
            }
            if (this.state && typeof this.state === "object") {
                this.state[key] = value;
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

    renderResultCardWarnings() {
        // Делегируем полностью модулю resultCard
        return this.resultCard?.renderResultCardWarnings?.();
    }

    updatePreflightPanel() {
        const getState = (key, defaultValue = null) => {
            if (typeof this.safeGetState === "function") {
                return this.safeGetState(key, defaultValue);
            }
            const value = this.stateManager?.get?.(key);
            const fallback = this.state?.[key];
            const resolved = value == null ? fallback : value;
            return resolved == null ? defaultValue : resolved;
        };
        const setState = (key, value) => {
            if (typeof this.safeSetState === "function") {
                this.safeSetState(key, value);
                return;
            }
            if (this.stateManager?.set) {
                this.stateManager.set(key, value);
            }
            if (this.state && typeof this.state === "object") {
                this.state[key] = value;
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

        return renderPreflightPanel(this.elements.preflightPanel, this.elements.preflightList, warnings);
    }

    selectVoice(id, options) {
        return this.voiceCoordinator?.selectVoice(id, options) ?? this.voiceSelection?.selectVoice(id, options);
    }

    selectVoiceRu(id, options) {
        return this.voiceCoordinator?.selectVoiceRu(id, options) ?? this.voiceSelection?.selectVoiceRu(id, options);
    }

    selectVoiceEn(id, options) {
        return this.voiceCoordinator?.selectVoiceEn(id, options) ?? this.voiceSelection?.selectVoiceEn(id, options);
    }

    ensureValidVoiceSelection() {
        if (this.voiceCoordinator?.ensureValidVoiceSelection) {
            return this.voiceCoordinator.ensureValidVoiceSelection();
        }
        return this.voiceSelection?.ensureValidVoiceSelection?.();
    }

    renderVoiceSelects() {
        if (this.voiceCoordinator?.renderVoiceSelects) {
            return this.voiceCoordinator.renderVoiceSelects();
        }
        return this.voiceSelection?.renderVoiceSelects?.() || renderVoiceSelectsView(this.elements, this.state, voices);
    }

    renderVoices() {
        if (this.voiceCoordinator?.renderVoices) {
            return this.voiceCoordinator.renderVoices();
        }
        return this.voiceSelection?.renderVoices?.() || renderVoiceSelectsView(this.elements, this.state, voices);
    }

    syncMixedLanguagePayloadFromText() {
        const text = (this.elements.text?.value || "").trim();
        if (this.stateManager.get("mixedLanguageUI")) {
            this.stateManager.set("mixedLanguagePayload", true);
        } else {
            this.stateManager.set("mixedLanguagePayload", detectMixedLanguageContent(text));
        }
    }

    refreshPresetUI() {
        const id = this.elements.qualityPreset?.value || this.stateManager.get("activePreset") || "custom";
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
        if (this.stateManager.get("mixedLanguageUI") === enabled) return;
        this.stateManager.set("mixedLanguageUI", enabled);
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
            ui_mixed: this.stateManager.get("mixedLanguageUI"),
            payload_mixed: this.stateManager.get("mixedLanguagePayload"),
            language: this.stateManager.get("currentLanguage"),
            voice_ru: this.stateManager.get("selectedVoiceRu"),
            voice_en: this.stateManager.get("selectedVoiceEn"),
            text_has_mixed_chars: /[a-zA-Z]/.test(text) && /[а-яА-Я]/.test(text),
        });
        this.notify.show(this.stateManager.get("mixedLanguageUI") ? "🌐 Смешанный режим (RU+EN)" : "Один язык в интерфейсе", "info");
        this.updateSynthesisHint();
    }

    handleLanguageChange(language) {
        const normalized = language === "en-US" ? "en-US" : "ru-RU";
        this.stateManager.set("currentLanguage", normalized);
        this.renderVoiceSelects();
        this.updateSynthesisHint();
    }

    async playVoicePreview(voiceId, language) {
        if (this.voiceCoordinator?.playVoicePreview) {
            return this.voiceCoordinator.playVoicePreview(voiceId, language);
        }
        // Built-in implementation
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
        if (this.stateManager.get("isProcessing") || this.stateManager?.get("isProcessing")) {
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
        // Делегируем полностью модулю resultCard
        if (this.resultCard?.updatePartialSynthesisBadge) {
            return this.resultCard.updatePartialSynthesisBadge(active, message);
        }
        // fallback для старых тестов и совместимости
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
        // Делегируем полностью модулю resultCard
        return this.resultCard?.setupPartialSynthesisBadgeToggle?.();
    }

    playAudio(url, filename = "audio_file", fileSize = null) {
        return this.resultCard?.playAudio(url, filename, fileSize);
    }

    async cleanupFiles(days) {
        if (this.stateManager.get("isProcessing") || this.stateManager?.get("isProcessing")) {
            this.notify?.show("Во время синтеза очистка недоступна", "warning");
            return;
        }
        return this.history?.cleanupFiles(days, true);
    }

    async deleteAllFiles() {
        if (this.stateManager.get("isProcessing") || this.stateManager?.get("isProcessing")) {
            this.notify?.show("Во время синтеза удаление недоступно", "warning");
            return;
        }
        return this.history?.deleteAllFiles(true);
    }

    processPlainTextToReader() {
        return this.reader?.processPlainTextToReader();
    }

    initQuickSettingsPopoverInline() {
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

    _createDummyStateManager() {
        return {
            get: (key) => null,
            set: (key, value) => {},
            on: () => {},
            off: () => {},
        };
    }
}

if (!globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__) {
    const alreadyBooted = Boolean(window.app && window.app.__premiumAppInitialized);
    if (!alreadyBooted) {
        window.app = new PremiumApp();
        window.app.__premiumAppInitialized = true;
    }
}
