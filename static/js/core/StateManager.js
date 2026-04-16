import eventBus from "./EventBus.js";

/**
 * @typedef {Record<string, unknown>} AnyState
 */

/**
 * @template {AnyState} T
 * @typedef {{ oldValue: T[keyof T] | undefined, newValue: T[keyof T] }} StateChangePayload
 */

/**
 * Централизованный менеджер состояния приложения.
 * Хранит состояние и уведомляет подписчиков через EventBus.
 * 
 * Использование:
 *   stateManager.set('selectedVoice', 'jane');
 *   stateManager.subscribe('selectedVoice', (payload) => console.log(payload));
 *   stateManager.onAnyChange(({ key, oldValue, newValue }) => console.log(key, oldValue, newValue));
 */
/**
 * @template {AnyState} T
 */
class StateManager {
    /**
     * @param {T} [initialState]
     * @param {{ storagePrefix?: string, persistentKeys?: Set<string> }} [options]
     */
    constructor(initialState = {}, options = {}) {
        this.storagePrefix = options.storagePrefix || "premium_tts_v1_";
        this.persistentKeys =
            options.persistentKeys ||
            new Set([
                "selectedVoice",
                "selectedVoiceRu",
                "selectedVoiceEn",
                "currentLanguage",
                "language",
                "settings",
                "files",
                "historyItems",
                "recentHistory",
                "synthFormat",
                "synthSampleRate",
                "synthSpeed",
                "synthEmotion",
                "synthStyle",
                "useSsml",
            ]);

        this.defaults = { ...initialState };
        this.state = this._hydrateInitialState(initialState);
    }

    _storageKey(key) {
        return `${this.storagePrefix}${key}`;
    }

    _canUseStorage() {
        try {
            return typeof localStorage !== "undefined";
        } catch {
            return false;
        }
    }

    _isValidPersistedValue(key, value) {
        const defaultValue = this.defaults[key];
        if (defaultValue === undefined) return true;
        if (defaultValue === null) return value === null || typeof value === "string";
        if (Array.isArray(defaultValue)) return Array.isArray(value);
        return typeof value === typeof defaultValue;
    }

    _hydrateInitialState(initialState = {}) {
        const hydrated = { ...initialState };
        if (!this._canUseStorage()) return hydrated;

        for (const key of this.persistentKeys) {
            const storageKey = this._storageKey(key);
            try {
                const raw = localStorage.getItem(storageKey);
                if (raw === null) continue;

                const parsed = JSON.parse(raw);
                if (this._isValidPersistedValue(key, parsed)) {
                    hydrated[key] = parsed;
                } else {
                    localStorage.removeItem(storageKey);
                }
            } catch {
                try {
                    localStorage.removeItem(storageKey);
                } catch {
                    // Ignore storage cleanup errors.
                }
            }
        }

        // Runtime-only state must always be reset on app start.
        hydrated.isProcessing = false;
        return hydrated;
    }

    _persistValue(key, value) {
        if (!this.persistentKeys.has(key)) return;
        if (!this._canUseStorage()) return;

        try {
            localStorage.setItem(this._storageKey(key), JSON.stringify(value));
        } catch {
            // Ignore persistence failures (quota/private mode), state still updates in memory.
        }
    }

    /**
     * Получить значение по ключу
     * @template {keyof T & string} K
     * @param {K} key
     * @returns {T[K]}
     */
    get(key) {
        return this.state[key];
    }

    /**
     * Установить значение и уведомить подписчиков
        * @template {keyof T & string} K
        * @param {K} key
        * @param {T[K]} value
     */
    set(key, value) {
        // Пропустить, если значение не изменилось
        if (this.state[key] === value) return;

        const oldValue = this.state[key];
        this.state[key] = value;
        this._persistValue(key, value);

        // Emit специфичное событие для ключа: state:voiceName:change
        eventBus.emit(`state:${key}:change`, {
            oldValue,
            newValue: value,
        });

        // Emit общее событие state:change
        eventBus.emit("state:change", {
            key,
            oldValue,
            newValue: value,
        });
    }

    /**
     * Получить весь state (копию)
     */
    getAll() {
        return { ...this.state };
    }

    /**
     * Обновить несколько значений одновременно
     */
    update(updates = {}) {
        Object.entries(updates).forEach(([key, value]) => {
            this.set(key, value);
        });
    }

    /**
     * Подписаться на изменения конкретного ключа
     * @returns {Function} функция для отписки
     */
    subscribe(key, listener) {
        return eventBus.on(`state:${key}:change`, listener);
    }

    /**
     * Подписаться на любые изменения состояния
     * @returns {Function} функция для отписки
     */
    onAnyChange(listener) {
        return eventBus.on("state:change", listener);
    }

    /**
     * Сбросить состояние к начальному значению
     */
    reset(initialState = {}) {
        this.defaults = { ...initialState };
        this.state = { ...initialState };
        eventBus.emit("state:reset", {});
    }
}

/**
 * Глобальный singleton экземпляр с предустановленным состоянием
 */
export { StateManager };

export const stateManager = new StateManager({
    // Выбранные голоса
    selectedVoice: null,
    selectedVoiceRu: null,
    selectedVoiceEn: null,

    // UI/режимы
    mixedLanguageUI: false,
    mixedLanguagePayload: false,
    activePreset: "custom",
    isApplyingPreset: false,

    // Файлы на синтез
    files: [],

    // Статус сети
    isOnline:
        typeof navigator !== "undefined"
            ? navigator.onLine
            : true,

    // Обработка
    isProcessing: false,
    voicesLoading: true,
    voicesLoadError: false,
    voicesFallbackActive: false,
    voiceLoadAttempts: 0,
    lastSynthesisMeta: { ssmlEnabled: false, ssmlAuto: false },
    resultCardWarnings: { preflight: [], runtime: [] },

    // Язык
    currentLanguage: "ru-RU",
    language: "ru-RU",

    // Режимы
    readerModeActive: false,
    mixedLanguageMode: false,

    // История
    historyItems: [],
    recentHistory: [],

    // Настройки (агрегированный объект для совместимости)
    settings: {},

    // Runtime-only синтез (не персистим)
    synthesisActive: false,
    synthesisProgressVisible: false,
    synthesisProgress: null,
    synthesisProgressError: null,
    synthesisProgressComplete: null,
    lastSynthesisSuccess: null,
    lastSynthesisError: null,

    // Параметры синтеза (опционально)
    synthFormat: "mp3",
    synthSampleRate: "48000",
    synthSpeed: "1.0",
    synthEmotion: "neutral",
    synthStyle: "default",
    useSsml: false,
});

export default stateManager;
