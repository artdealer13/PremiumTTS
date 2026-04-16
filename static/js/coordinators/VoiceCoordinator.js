/**
 * VoiceCoordinator — управление голосами
 * Отвечает за: загрузку голосов, выбор, рендер селектов, fallback-логику
 */

import {
    ensureValidVoiceSelection as ensureValidVoiceSelectionView,
    renderVoiceSelects as renderVoiceSelectsView,
} from "../modules/voicesUI.js";

const fallbackVoices = {
    "ru-RU": [
        { id: "marina", name: "Марина", emoji: "👩", tier: "premium", roles: ["friendly", "cheerful", "oratory", "neutral", "whisper"], backup: false },
        { id: "alena", name: "Алёна", emoji: "👩", tier: "premium", roles: ["neutral", "good"], backup: false },
        { id: "dasha", name: "Даша", emoji: "👩", tier: "premium", roles: ["neutral", "cheerful", "friendly"], backup: false },
        { id: "kirill", name: "Кирилл", emoji: "👨", tier: "premium", roles: ["neutral", "strict", "cheerful"], backup: false },
        { id: "filipp", name: "Филипп", emoji: "👨", tier: "standard", roles: [], backup: true },
    ],
    "en-US": [
        { id: "john", name: "John", emoji: "👨", tier: "standard", roles: [], backup: false },
    ],
};

const FRONTEND_BUILD = "20260409-voicesfix1";
const VOICE_LOAD_MS = 10_000;

function isBootQuietActive() {
    return typeof window !== "undefined" && Number(window.__magnoliaBootQuietUntil || 0) > Date.now();
}

export default class VoiceCoordinator {
    constructor(options = {}) {
        this.stateManager = options.stateManager;
        this.eventBus = options.eventBus;
        this.elements = options.elements;
        this.api = options.api;
        this.voiceManager = options.voiceManager;
        this.voiceSelection = options.voiceSelection;
        this.notify = options.notify;
        this.logFrontend = options.logFrontend;
        this.frontendHealth = options.frontendHealth;
        this.voicesRef = options.voicesRef; // Reference to global voices object { "ru-RU": [], "en-US": [] }
        this.app = options.app; // For fallback access to methods
    }

    /**
     * Safe state accessors (compatible with mocks)
     */
    _getState(key, defaultValue = null) {
        if (typeof this.stateManager?.get === "function") {
            const value = this.stateManager.get(key);
            return value == null ? defaultValue : value;
        }
        return defaultValue;
    }

    _setState(key, value) {
        if (typeof this.stateManager?.set === "function") {
            this.stateManager.set(key, value);
        }
    }

    /**
     * Main voice loading logic
     */
    async loadVoices(options = {}) {
        const silent = Boolean(options?.silent);
        const bootQuiet = silent || isBootQuietActive();

        this._setState("voicesLoading", true);
        this._setState("voicesLoadError", false);
        this._setState("voicesFallbackActive", false);

        const voiceErr = document.getElementById("voiceLoadError");
        if (voiceErr) voiceErr.classList.add("hidden");

        this.renderVoices();

        // Check offline
        if (typeof navigator !== "undefined" && !navigator.onLine) {
            this.voicesRef["ru-RU"] = fallbackVoices["ru-RU"];
            this.voicesRef["en-US"] = fallbackVoices["en-US"];
            this._setState("voicesLoading", false);
            this._setState("voicesFallbackActive", true);
            this.frontendHealth.modules.voices = "offline";
            this.ensureValidVoiceSelection();
            this.renderVoices();
            return;
        }

        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), VOICE_LOAD_MS);

        try {
            const payload = await this.api.getVoices({ signal: controller.signal });
            clearTimeout(timeoutId);

            const definitions = payload?.voices || {};
            this.voicesRef["ru-RU"] = (definitions["ru-RU"]?.voices || fallbackVoices["ru-RU"])
                .map((voice) => ({
                    id: voice.id,
                    name: voice.name || voice.id,
                    emoji: voice.gender === "male" ? "👨" : "👩",
                    tier: voice.tier || "standard",
                    roles: Array.isArray(voice.roles) ? voice.roles : [],
                    backup: Boolean(voice.backup),
                }));
            this.voicesRef["en-US"] = (definitions["en-US"]?.voices || fallbackVoices["en-US"])
                .map((voice) => ({
                    id: voice.id,
                    name: voice.name || voice.id,
                    emoji: voice.gender === "male" ? "👨" : "👩",
                    tier: voice.tier || "standard",
                    roles: Array.isArray(voice.roles) ? voice.roles : [],
                    backup: Boolean(voice.backup),
                }));

            this._setState("voiceLoadAttempts", 0);
            this.frontendHealth.modules.voices = "ok";

            window.__magnoliaVoicesState = {
                build: FRONTEND_BUILD,
                ruCount: this.voicesRef["ru-RU"]?.length || 0,
                enCount: this.voicesRef["en-US"]?.length || 0,
                loadedAt: new Date().toISOString(),
            };

            console.info(
                `[Magnolia Voices] build=${FRONTEND_BUILD} ru=${window.__magnoliaVoicesState.ruCount} en=${window.__magnoliaVoicesState.enCount}`,
            );

            this.logFrontend("info", "voices_loaded", "Voice definitions loaded", {
                ruCount: this.voicesRef["ru-RU"]?.length || 0,
                enCount: this.voicesRef["en-US"]?.length || 0,
            });
        } catch (err) {
            clearTimeout(timeoutId);

            const attempts = Number(this._getState("voiceLoadAttempts", 0) || 0) + 1;
            this._setState("voiceLoadAttempts", attempts);

            if (bootQuiet) {
                this.applyFallbackVoices();
            } else {
                this.showVoiceLoadError(err);
                if (attempts >= 2) {
                    this.applyFallbackVoices();
                } else {
                    this.voicesRef["ru-RU"] = [];
                    this.voicesRef["en-US"] = [];
                }
                this.logFrontend("warning", "voices_fallback", "Using fallback voices due to /voices error", {
                    reason: err?.message || String(err),
                    attempts,
                });
            }
            this.frontendHealth.modules.voices = "degraded";
        } finally {
            this._setState("voicesLoading", false);
            this.ensureValidVoiceSelection();
            this.renderVoices();
        }
    }

    showVoiceLoadError(error) {
        this._setState("voicesLoadError", true);

        const voiceErr = document.getElementById("voiceLoadError");
        const retryBtn = document.getElementById("retryVoicesBtn");
        const attempts = this._getState("voiceLoadAttempts", 0);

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
        this.voicesRef["ru-RU"] = fallbackVoices["ru-RU"];
        this.voicesRef["en-US"] = fallbackVoices["en-US"];
        this._setState("voicesFallbackActive", true);
    }

    /**
     * Voice selection delegation
     */
    selectVoice(id, options) {
        return this.voiceSelection?.selectVoice(id, options);
    }

    selectVoiceRu(id, options) {
        return this.voiceSelection?.selectVoiceRu(id, options);
    }

    selectVoiceEn(id, options) {
        return this.voiceSelection?.selectVoiceEn(id, options);
    }

    /**
     * Voice rendering
     */
    ensureValidVoiceSelection() {
        if (this.voiceSelection?.ensureValidVoiceSelection) {
            return this.voiceSelection.ensureValidVoiceSelection();
        }
        // Fallback if voiceSelection is not fully initialized
        ensureValidVoiceSelectionView(
            this.app?.state || {},
            this.voicesRef
        );
    }

    renderVoiceSelects() {
        if (this.voiceSelection?.renderVoiceSelects) {
            return this.voiceSelection.renderVoiceSelects();
        }
        // Fallback direct render
        renderVoiceSelectsView(this.elements, this.app?.state || {}, this.voicesRef);
    }

    renderVoices() {
        this.ensureValidVoiceSelection();
        this.renderVoiceSelects();
        if (this.app?.state && !this.app.state.selectedVoice) {
            this.app.state.selectedVoice =
                (this.voicesRef[this.app.state.currentLanguage] || [])[0]?.id || null;
        }
        this.app?.updateSynthesisHint?.();
    }

    /**
     * Voice preview (related to voice selection UI)
     */
    async playVoicePreview(voiceId, language) {
        try {
            const response = await this.api.getVoicePreview(voiceId, language);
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

    dispose() {
        // Cleanup if needed
    }
}
