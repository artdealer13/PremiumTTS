// @vitest-environment jsdom
/**
 * Sprint A3 — happy path и ошибки handleSubmit (без реального fetch).
 * Валидация в приложении — gate `{ valid, errors }`.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { SynthesisModule } from "../../static/js/modules/synthesis.js";
import eventBus from "../../static/js/core/EventBus.js";

function mountSynthesisDom() {
    document.body.innerHTML = `
        <div id="progressSection" class="hidden"></div>
        <div class="progress-bar"><div id="progressFill"></div></div>
        <span id="progressText"></span>
        <span id="estimatedTime"></span>
        <span id="currentChunk">0</span>
        <span id="totalChunks">0</span>
        <span id="progressPercent">0%</span>
        <input type="radio" name="outputType" value="combined" checked />
        <audio id="audioPlayer"></audio>
        <button type="submit" id="synthesisBtn">Синтезировать</button>
    `;
}

function okResponse(partialOptions = null) {
    const blob = new Blob(["fake-audio"], { type: "audio/mpeg" });
    const h = {
        "content-disposition": 'attachment; filename="test.mp3"',
        "x-output-type": "combined",
        "x-saved-files-count": "1",
        "x-partial": "false",
    };
    if (partialOptions?.partial) {
        h["x-partial"] = "true";
        h["x-partial-message"] = partialOptions.messageEncoded || encodeURIComponent("1 из 3 сегментов");
    }
    return {
        ok: true,
        headers: new Headers(h),
        blob: async () => blob,
    };
}

function createModule(overrides = {}) {
    const state = {
        mixedLanguagePayload: false,
        selectedVoice: "jane",
        selectedVoiceRu: "jane",
        selectedVoiceEn: "john",
        currentLanguage: "ru-RU",
        readerModeActive: false,
        isProcessing: false,
        ...(overrides.state || {}),
    };

    const onSetProcessing = vi.fn((v) => {
        state.isProcessing = v;
    });

    const api = {
        synthesizePremium: vi.fn().mockResolvedValue(okResponse()),
        synthesizeReader: vi.fn(),
        ...(overrides.api || {}),
    };

    const notify = { show: vi.fn() };
    const onAudioReady = vi.fn();
    const onDone = vi.fn(async () => {});

    const mod = new SynthesisModule({
        api,
        state,
        elements: {
            text: { value: "Текст для синтеза" },
            format: { value: "mp3" },
            sampleRate: { value: "48000" },
            speed: { value: "1.0" },
            emotion: { value: "neutral" },
            style: { value: "default" },
            useSsml: { checked: false },
            progressSection: document.getElementById("progressSection"),
            progressPercent: document.getElementById("progressPercent"),
            currentChunk: document.getElementById("currentChunk"),
            totalChunks: document.getElementById("totalChunks"),
            ...(overrides.elements || {}),
        },
        notify,
        resources: {},
        onSetProcessing,
        onAudioReady,
        onDone,
        validateBeforeSynthesis: overrides.validateBeforeSynthesis,
        applyValidationFailure: overrides.applyValidationFailure,
        onSynthesisErrorRecovery: overrides.onSynthesisErrorRecovery,
    });

    return { mod, api, state, onSetProcessing, onAudioReady, notify };
}

describe("SynthesisModule.handleSubmit — happy path и ошибки", () => {
    const URLImpl = globalThis.URL;
    const OriginalEventSource = globalThis.EventSource;
    let originalCreateObjectURL;
    let originalRevokeObjectURL;
    let eventSourceInstances = [];

    beforeEach(() => {
        vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
        mountSynthesisDom();
        
        // Подписываемся на события SynthesisModule и применяем их к DOM
        eventBus.on("synthesis:progress", (payload) => {
            const progressPercent = document.getElementById("progressPercent");
            const progressText = document.getElementById("progressText");
            const estimatedTime = document.getElementById("estimatedTime");
            const currentChunk = document.getElementById("currentChunk");
            const totalChunks = document.getElementById("totalChunks");
            
            if (progressPercent) progressPercent.textContent = `${Math.round(payload.progress)}%`;
            if (progressText) {
                const elapsed = payload.secondsElapsed || 0;
                progressText.textContent = `${elapsed} сек`;
            }
            if (estimatedTime) {
                const remaining = payload.estimatedRemaining || 0;
                estimatedTime.textContent = `${remaining} сек`;
            }
            if (currentChunk && payload.chunkDone !== undefined) {
                currentChunk.textContent = String(payload.chunkDone);
            }
            if (totalChunks && payload.totalChunks !== undefined) {
                totalChunks.textContent = String(payload.totalChunks);
            }
        });
        
        eventBus.on("synthesis:progress:update", (payload) => {
            const progressPercent = document.getElementById("progressPercent");
            const progressFill = document.getElementById("progressFill");
            
            if (progressPercent) progressPercent.textContent = `${Math.round(payload.percent)}%`;
            if (progressFill) progressFill.style.width = `${payload.percent}%`;
        });
        
        eventBus.on("synthesis:progress:show", () => {
            const progressSection = document.getElementById("progressSection");
            if (progressSection) {
                progressSection.classList.remove("hidden");
            }
        });
        
        eventBus.on("synthesis:progress:hide", () => {
            const progressSection = document.getElementById("progressSection");
            if (progressSection) {
                // Apply fadeout animation first
                progressSection.classList.add("progress-section--fadeout");
                // Then hide after animation delay (matching appShell behavior)
                setTimeout(() => {
                    progressSection.classList.add("hidden");
                    progressSection.classList.remove("progress-section--fadeout");
                }, 260);
            }
        });
        
        originalCreateObjectURL = URLImpl.createObjectURL;
        originalRevokeObjectURL = URLImpl.revokeObjectURL;
        URLImpl.createObjectURL = vi.fn(() => "blob:http://localhost/fake-audio.mp3");
        URLImpl.revokeObjectURL = vi.fn();

        eventSourceInstances = [];
        globalThis.EventSource = vi.fn((url) => {
            const listeners = new Map();
            const src = {
                url,
                addEventListener: (event, cb) => listeners.set(event, cb),
                emit: (event, payload) => listeners.get(event)?.({ data: JSON.stringify(payload) }),
                close: vi.fn(),
                onerror: null,
            };
            eventSourceInstances.push(src);
            return src;
        });
    });

    afterEach(() => {
        URLImpl.createObjectURL = originalCreateObjectURL;
        URLImpl.revokeObjectURL = originalRevokeObjectURL;
        globalThis.EventSource = OriginalEventSource;
        vi.useRealTimers();
        vi.restoreAllMocks();
        document.body.innerHTML = "";
        eventBus.listeners.clear(); // Очищаем все подписки
    });

    it("SSE progress updates progress bar and timing text", async () => {
        let resolveResponse;
        const pendingResponse = new Promise((resolve) => {
            resolveResponse = () => resolve(okResponse());
        });

        const { mod, api } = createModule({
            api: {
                synthesizePremium: vi.fn().mockImplementation(() => pendingResponse),
                synthesizeReader: vi.fn(),
            },
        });

        const submitPromise = mod.handleSubmit({ preventDefault: vi.fn() });
        expect(api.synthesizePremium).toHaveBeenCalledTimes(1);
        expect(eventSourceInstances.length).toBe(1);

        eventSourceInstances[0].emit("progress", {
            progress: 42,
            seconds_elapsed: 8,
            estimated_remaining: 12,
            chunk_done: 2,
            total_chunks: 5,
        });

        expect(document.getElementById("progressPercent").textContent).toBe("42%");
        expect(document.getElementById("progressText").textContent).toContain("8 сек");
        expect(document.getElementById("estimatedTime").textContent).toContain("12 сек");

        resolveResponse();
        await submitPromise;
    });

    it("валидный сабмит → API вызывается, processing on/off", async () => {
        const { mod, api, onSetProcessing } = createModule();
        const ev = { preventDefault: vi.fn() };
        const p = mod.handleSubmit(ev);
        await p;
        await vi.runAllTimersAsync();
        expect(ev.preventDefault).toHaveBeenCalled();
        expect(onSetProcessing).toHaveBeenCalledWith(true);
        expect(api.synthesizePremium).toHaveBeenCalled();
        expect(onSetProcessing).toHaveBeenCalledWith(false);
    });

    it("после успеха progressFill 100%, onAudioReady получает blob и filename", async () => {
        const { mod, onAudioReady } = createModule();
        await mod.handleSubmit({ preventDefault: vi.fn() });
        await vi.runAllTimersAsync();
        const fill = document.getElementById("progressFill");
        expect(fill.style.width).toBe("100%");
        expect(onAudioReady).toHaveBeenCalled();
        const arg = onAudioReady.mock.calls[0][0];
        expect(arg.filename).toBe("test.mp3");
        expect(arg.blob).toBeInstanceOf(Blob);
        expect(String(arg.audioUrl)).toMatch(/^blob:/);
        expect(arg.partial).toBe(false);
    });

    it("x-partial true → onAudioReady с partial и partialMessage", async () => {
        const { mod, api, onAudioReady } = createModule({
            api: {
                synthesizePremium: vi.fn().mockResolvedValue(okResponse({ partial: true })),
                synthesizeReader: vi.fn(),
            },
        });
        await mod.handleSubmit({ preventDefault: vi.fn() });
        await vi.runAllTimersAsync();
        expect(onAudioReady).toHaveBeenCalled();
        const arg = onAudioReady.mock.calls[0][0];
        expect(arg.partial).toBe(true);
        expect(arg.partialMessage).toBe("1 из 3 сегментов");
    });

    it("прогресс скрывается после задержки успеха (3s)", async () => {
        const { mod } = createModule();
        await mod.handleSubmit({ preventDefault: vi.fn() });
        const section = document.getElementById("progressSection");
        expect(section.classList.contains("hidden")).toBe(false);
        await vi.advanceTimersByTimeAsync(2500);
        expect(section.classList.contains("hidden")).toBe(true);
    });

    it("gate valid === false → API не вызывается", async () => {
        const { mod, api, onSetProcessing } = createModule({
            validateBeforeSynthesis: () => ({ valid: false, errors: [{ message: "Стоп" }] }),
            applyValidationFailure: vi.fn(),
        });
        await mod.handleSubmit({ preventDefault: vi.fn() });
        expect(api.synthesizePremium).not.toHaveBeenCalled();
        expect(onSetProcessing).not.toHaveBeenCalledWith(true);
    });

    it("API 500 → emits synthesis:error, processing сброшен", async () => {
        const { mod, api, onSetProcessing } = createModule();
        const emitSpy = vi.spyOn(eventBus, "emit");
        api.synthesizePremium.mockRejectedValueOnce(new Error("500 server boom"));
        await mod.handleSubmit({ preventDefault: vi.fn() });
        await vi.runAllTimersAsync();
        expect(emitSpy).toHaveBeenCalledWith(
            "synthesis:error",
            expect.objectContaining({
                message: "500 server boom",
                errorName: "Error",
                aborted: false,
            }),
        );
        expect(onSetProcessing).toHaveBeenCalledWith(false);
    });

    it("AbortError → processing сброшен", async () => {
        const { mod, api, onSetProcessing } = createModule();
        const err = new Error("aborted");
        err.name = "AbortError";
        api.synthesizePremium.mockRejectedValueOnce(err);
        await mod.handleSubmit({ preventDefault: vi.fn() });
        await vi.advanceTimersByTimeAsync(300);
        expect(onSetProcessing).toHaveBeenCalledWith(false);
    });

    it("двойной вызов подряд — второй отклонён, один запрос API", async () => {
        const { mod, api, state } = createModule();
        let resolveFirst;
        api.synthesizePremium.mockImplementation(
            () =>
                new Promise((resolve) => {
                    resolveFirst = () => resolve(okResponse());
                }),
        );
        const ev = { preventDefault: vi.fn() };
        const p1 = mod.handleSubmit(ev);
        expect(state.isProcessing).toBe(true);
        await mod.handleSubmit(ev);
        expect(api.synthesizePremium).toHaveBeenCalledTimes(1);
        resolveFirst();
        await p1;
        expect(state.isProcessing).toBe(false);
    });
});
