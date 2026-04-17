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
import { installAppShell } from "./modules/appShell.js";
import { createSynthesisErrorHandler } from "./modules/synthesisErrorRecovery.js";
import {
    applyGlobalProcessingLock as applyGlobalProcessingLockView,
    applyValidationFailure as applyValidationFailureView,
    logFrontend as logFrontendView,
    markFrontendBroken as markFrontendBrokenView,
    notifyFrontendHealth as notifyFrontendHealthView,
    onSynthesisTelemetryStart as onSynthesisTelemetryStartView,
    reportAbandonedSynthesisIfAny as reportAbandonedSynthesisIfAnyView,
    reportFrontendEvent as reportFrontendEventView,
    retrySynthesisFromHistory as retrySynthesisFromHistoryView,
    syncSynthesisMetaSummary as syncSynthesisMetaSummaryView,
    updatePartialSynthesisBadge as updatePartialSynthesisBadgeView,
    updateSynthesisButtonState as updateSynthesisButtonStateView,
    validateBeforeSynthesis as validateBeforeSynthesisView,
} from "./modules/appHelpers.js";
import {
    applyMixedLanguageUI as applyMixedLanguageUIView,
    applyPillSelection as applyPillSelectionView,
    cleanupFiles as cleanupFilesView,
    closeConfirmModal as closeConfirmModalView,
    deleteAllFiles as deleteAllFilesView,
    deleteCurrentAudio as deleteCurrentAudioView,
    initQuickSettingsPopoverInline as initQuickSettingsPopoverInlineView,
    initSprint4Features as initSprint4FeaturesView,
    openConfirmModal as openConfirmModalView,
    pingApiHealth as pingApiHealthView,
    renderHealthDetails as renderHealthDetailsView,
    setupCancelHandler as setupCancelHandlerView,
    setupConfirmModal as setupConfirmModalView,
    setupFrontendHealthIndicator as setupFrontendHealthIndicatorView,
    setupUploadHandlers as setupUploadHandlersView,
    shareCurrentAudio as shareCurrentAudioView,
    syncPillsFromControls as syncPillsFromControlsView,
} from "./modules/appUiOrchestrator.js";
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
import { createVoiceSelectionManager } from "./modules/voiceSelection.js";
import { createPreflightManager } from "./modules/preflightManager.js";
import { installSynthesisSubmitBindings } from "./modules/synthesisBindings.js";
import { installVoiceBindings } from "./modules/voiceBindings.js";
import { installUiTrackingBindings } from "./modules/uiTrackingBindings.js";
import { installAppEventBindings } from "./modules/appEventBindings.js";
import BootSequence from "./core/BootSequence.js";
import BootCoordinator from "./coordinators/BootCoordinator.js";
import NotificationCoordinator from "./coordinators/NotificationCoordinator.js";
import ReaderCoordinator from "./coordinators/ReaderCoordinator.js";
import ResultCardCoordinator from "./coordinators/ResultCardCoordinator.js";
import SynthesisCoordinator from "./coordinators/SynthesisCoordinator.js";
import VoiceCoordinator from "./coordinators/VoiceCoordinator.js";
import eventBus from "./core/EventBus.js";
import EVENTS from "./core/Events.js";
import stateManager from "./core/StateManager.js";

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
const IS_DEBUG_RUNTIME = Boolean(globalThis.__MAGNOLIA_DEBUG__) || (typeof location !== "undefined" && /^(localhost|127\.0\.0\.1|0\.0\.0\.0)$/.test(location.hostname));
let premiumAppInstance = null;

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
        this.bootCoordinator = null;
        this.notificationCoordinator = null;
        this.readerCoordinator = null;
        this.resultCardCoordinator = null;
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
        this.notificationCoordinator = new NotificationCoordinator({
            app: this,
            notify: this.notify,
            stateManager: this.stateManager,
            elements: this.elements,
            presetLabels: PRESET_LABELS,
            updateResultCardView,
        });
        this.readerCoordinator = new ReaderCoordinator({
            app: this,
            stateManager: this.stateManager,
            elements: this.elements,
            notify: this.notify,
            maxTextLength: TEXT_MAX_LENGTH,
            detectMixedLanguageContent,
        });
        this.resultCardCoordinator = new ResultCardCoordinator({
            app: this,
            stateManager: this.stateManager,
            elements: this.elements,
            resultCard: null,
            preflight: null,
            updateResultCardView,
            collectPreflightWarningsView,
            renderPreflightPanel,
            maxTextLength: TEXT_MAX_LENGTH,
            detectMixedLanguageContent,
        });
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
            this.resultCardCoordinator.resultCard = this.resultCard;
            this.resultCardCoordinator.preflight = this.preflight;
            this.stateManager.subscribe("selectedVoiceRu", ({ newValue }) => {
                this.stateManager.set("selectedVoiceRu", newValue);
                this.voiceCoordinator?.renderVoiceSelects();
            });
            this.stateManager.subscribe("selectedVoiceEn", ({ newValue }) => {
                this.stateManager.set("selectedVoiceEn", newValue);
                this.voiceCoordinator?.renderVoiceSelects();
            });
            this.stateManager.subscribe("currentLanguage", ({ newValue }) => {
                this.handleLanguageChange(newValue);
            });
            this.stateManager.subscribe("isProcessing", ({ newValue }) => {
                this.applyGlobalProcessingLock(Boolean(newValue));
            });
            // Initialize VoiceCoordinator
            this.voiceCoordinator = new VoiceCoordinator({
                app: this,
                voicesRef: voices,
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
            onSetProcessing: (v) => this.synthesisCoordinator.setProcessing(v),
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
                this.synthesisCoordinator.handlePartialSynthesisUi({ active, message });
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
                this.synthesisCoordinator.handleSynthesisDone();
            },
            });
            this.synthesisCoordinator = new SynthesisCoordinator({
                app: this,
                synthesisModule: this.synthesis,
            });
        } catch (err) {
            console.error("[Synthesis] Init failed:", err);
            this.frontendHealth.modules.synthesis = "failed";
            this.notify?.show("Модуль синтеза не инициализирован", "error");
        }

        this.bootCoordinator = new BootCoordinator({ app: this, apiClient: api });
        this.setupFrontendDiagnostics();
        this.setupSynthesisEventBindings();
        if (IS_DEBUG_RUNTIME) {
            this.bootCoordinator.initializeBootDiagnostics();
        }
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
        return this.bootCoordinator.setupFrontendDiagnostics();
    }

    markFrontendBroken(level, event, message, details = null) {
        if (IS_DEBUG_RUNTIME) {
            return this.bootCoordinator.markFrontendBroken(level, event, message, details);
        }
        return markFrontendBrokenView(this, level, event, message, details);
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
        return reportFrontendEventView(this, SESSION_ID, raw);
    }

    markSynthesisStarted() {
        sessionStorage.setItem("synthesis_started", String(Date.now()));
    }

    clearSynthesisStarted() {
        sessionStorage.removeItem("synthesis_started");
    }

    /** Sprint S3.2 — единый гейт перед синтезом */
    validateBeforeSynthesis() {
        return validateBeforeSynthesisView(this, TEXT_MAX_LENGTH);
    }

    applyValidationFailure(gate) {
        return applyValidationFailureView(this, gate);
    }

    onSynthesisTelemetryStart(data = {}) {
        return onSynthesisTelemetryStartView(this, data);
    }

    /** Sprint S3.3 */
    setProcessing(value) {
        return this.synthesisCoordinator.setProcessing(value);
    }

    updateSynthesisButtonState() {
        return updateSynthesisButtonStateView(this);
    }

    applyGlobalProcessingLock(isProcessing) {
        return applyGlobalProcessingLockView(isProcessing);
    }

    reportAbandonedSynthesisIfAny() {
        return reportAbandonedSynthesisIfAnyView(this);
    }

    async logFrontend(level, event, message, details = null, source = "browser", meta = {}) {
        return logFrontendView(api, level, event, message, details, source, meta);
    }

    async loadVoices(options = {}) {
        return this.voiceCoordinator.loadVoices(options);
    }

    showVoiceLoadError(error) {
        return this.voiceCoordinator.showVoiceLoadError(error);
    }

    applyFallbackVoices() {
        return this.voiceCoordinator.applyFallbackVoices();
    }

    async retrySynthesisFromHistory(item) {
        return retrySynthesisFromHistoryView(this, item);
    }

    synthesizeText(text, options = {}) {
        return this.synthesisCoordinator.startSynthesis(text, options);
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
            this.synthesisCoordinator.startSynthesis();
        });
    }

    setupUploadHandlers() {
        return setupUploadHandlersView(this, MAX_FILE_UPLOAD_BYTES);
    }

    updateCharCount() {
        return this.readerCoordinator.updateCharCount();
    }

    updateReaderPreview() {
        return this.readerCoordinator.updateReaderPreview();
    }

    setupConfirmModal() {
        return setupConfirmModalView(this);
    }

    openConfirmModal({ title = "Подтверждение", message = "Продолжить?", confirmText = "Подтвердить" } = {}) {
        return openConfirmModalView(this, { title, message, confirmText });
    }

    closeConfirmModal(confirmed) {
        return closeConfirmModalView(this, confirmed);
    }

    setupCancelHandler() {
        return setupCancelHandlerView(this);
    }

    setStatus(type, message) {
        return this.notificationCoordinator.setStatus(type, message);
    }

    updateBootProgress(step) {
        return this.bootCoordinator.updateBootProgress(step);
    }

    hideBootProgress() {
        return this.bootCoordinator.hideBootProgress();
    }

    onProcessingStart() {
        /* legacy — используйте setProcessing(true) */
        this.setProcessing(true);
    }

    onProcessingEnd() {
        return this.synthesisCoordinator.onProcessingEnd();
    }

    onSynthesisSuccess() {
        return this.synthesisCoordinator.onSynthesisSuccess();
    }

    onSynthesisError(humanMessage) {
        return this.synthesisCoordinator.onSynthesisError(humanMessage);
    }

    getResultCardLanguageLabel() {
        return getResultCardLanguageLabel(this.state);
    }

    getResultCardVoiceLabel() {
        return getResultCardVoiceLabel(this.state);
    }

    updateResultCard({ status = "idle", message = "" } = {}) {
        return this.resultCardCoordinator.updateResultCard({ status, message });
    }

    /** D2.3 — подстрока пресета для подсказки синтеза */
    getSynthesisPresetSubline() {
        return this.notificationCoordinator.getSynthesisPresetSubline();
    }

    updateSynthesisHint() {
        return this.notificationCoordinator.updateSynthesisHint();
    }

    updateReaderEntryState() {
        return this.readerCoordinator.updateReaderEntryState();
    }

    collectPreflightWarnings() {
        return this.resultCardCoordinator.collectPreflightWarnings();
    }

    setResultRuntimeWarnings(warnings = []) {
        return this.resultCardCoordinator.setResultRuntimeWarnings(warnings);
    }

    renderResultCardWarnings() {
        return this.resultCard?.renderResultCardWarnings?.();
    }

    updatePreflightPanel() {
        return this.resultCardCoordinator.updatePreflightPanel();
    }

    selectVoice(id, options) {
        return this.voiceCoordinator.selectVoice(id, options);
    }

    selectVoiceRu(id, options) {
        return this.voiceCoordinator.selectVoiceRu(id, options);
    }

    selectVoiceEn(id, options) {
        return this.voiceCoordinator.selectVoiceEn(id, options);
    }

    ensureValidVoiceSelection() {
        return this.voiceCoordinator.ensureValidVoiceSelection();
    }

    renderVoiceSelects() {
        return this.voiceCoordinator.renderVoiceSelects();
    }

    renderVoices() {
        return this.voiceCoordinator.renderVoices();
    }

    syncMixedLanguagePayloadFromText() {
        return this.syncMixedLanguagePayload();
    }

    syncMixedLanguagePayload() {
        return this.readerCoordinator.syncMixedLanguagePayload();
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
        return this.readerCoordinator.syncAdvancedSummaryFromControls();
    }

    syncSynthesisMetaSummary() {
        return syncSynthesisMetaSummaryView(this);
    }

    applyPillSelection(pill) {
        return applyPillSelectionView(this, pill);
    }

    syncPillsFromControls() {
        return syncPillsFromControlsView(this);
    }

    notifyFrontendHealth(kind, data = {}) {
        return notifyFrontendHealthView(this, kind, data);
    }

    renderHealthIndicatorUI() {
        return this.bootCoordinator.renderHealthIndicatorUI();
    }

    renderHealthDetails() {
        return renderHealthDetailsView(this);
    }

    setupFrontendHealthIndicator() {
        return setupFrontendHealthIndicatorView(this);
    }

    async pingApiHealth(options = {}) {
        return pingApiHealthView(this, api, SS_TELEMETRY_HEALTH_OK, options);
    }

    async refreshFrontendStatus(options = {}) {
        return this.bootCoordinator.refreshFrontendStatus(options);
    }

    applyMixedLanguageUI(enabled) {
        return applyMixedLanguageUIView(this, enabled);
    }

    handleLanguageChange(language) {
        const normalized = language === "en-US" ? "en-US" : "ru-RU";
        this.stateManager.set("currentLanguage", normalized);
        this.renderVoiceSelects();
        this.updateSynthesisHint();
    }

    async playVoicePreview(voiceId, language) {
        return this.voiceCoordinator.playVoicePreview(voiceId, language);
    }

    showAudioWaitingState() {
        return this.resultCardCoordinator.showAudioWaitingState();
    }

    async shareCurrentAudio() {
        return shareCurrentAudioView(this);
    }

    async deleteCurrentAudio() {
        return deleteCurrentAudioView(this);
    }

    initSprint4Features() {
        return initSprint4FeaturesView(this);
    }

    updatePartialSynthesisBadge(active, message = "") {
        return updatePartialSynthesisBadgeView(this, active, message);
    }

    setupPartialSynthesisBadgeToggle() {
        return this.resultCard.setupPartialSynthesisBadgeToggle();
    }

    playAudio(url, filename = "audio_file", fileSize = null) {
        return this.resultCard.playAudio(url, filename, fileSize);
    }

    async cleanupFiles(days) {
        return cleanupFilesView(this, days);
    }

    async deleteAllFiles() {
        return deleteAllFilesView(this);
    }

    processPlainTextToReader() {
        return this.reader?.processPlainTextToReader();
    }

    initQuickSettingsPopoverInline() {
        return initQuickSettingsPopoverInlineView(this, SS_TELEMETRY_QUICK_SETTINGS_FIRST);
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
    const alreadyBooted = Boolean(premiumAppInstance && premiumAppInstance.__premiumAppInitialized);
    if (!alreadyBooted) {
        premiumAppInstance = new PremiumApp();
        premiumAppInstance.__premiumAppInitialized = true;
        if (IS_DEBUG_RUNTIME) {
            window.app = premiumAppInstance;
        }
    }
}
