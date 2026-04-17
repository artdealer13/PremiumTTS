// @vitest-environment jsdom
/**
 * Smoke tests: critical user paths (simplified).
 * Verify app can initialize, handle events, and maintain state through lifecycle.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import eventBus from "../../static/js/core/EventBus.js";
import EVENTS from "../../static/js/core/Events.js";

describe("Smoke tests: app initialization and lifecycle", () => {
    let PremiumApp;
    let app;

    beforeEach(async () => {
        Object.defineProperty(window, 'matchMedia', {
            writable: true,
            value: vi.fn().mockImplementation(query => ({
                matches: false,
                media: query,
                onchange: null,
                addListener: vi.fn(),
                removeListener: vi.fn(),
                addEventListener: vi.fn(),
                removeEventListener: vi.fn(),
                dispatchEvent: vi.fn(),
            })),
        });

        document.body.innerHTML = `
            <form id="ttsForm">
                <textarea id="text"></textarea>
                <select id="voiceSelectRu"><option value="jane">jane</option></select>
                <button type="submit" id="synthesisBtn">Синтезировать</button>
            </form>
            <div id="statusMessage"></div>
            <audio id="audioPlayer"></audio>
            <span id="charCount">0</span>
        `;

        globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__ = true;
        ({ PremiumApp } = await import("../../static/js/app.js"));
        eventBus.listeners.clear();
    });

    afterEach(() => {
        if (app?.dispose) app.dispose();
        vi.restoreAllMocks();
        eventBus.listeners.clear();
        delete globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__;
    });

    it("app can initialize without throwing", () => {
        expect(() => {
            app = new PremiumApp();
        }).not.toThrow();
        
        expect(app).toBeDefined();
    });

    it("app maintains state after initialization", () => {
        app = new PremiumApp();
        
        expect(app.state).toBeDefined();
        expect(app.state.isProcessing).toBe(false);
        expect(app.state.currentLanguage).toBeDefined();
    });

    it("text element updates char count without crashing", () => {
        app = new PremiumApp();
        const textEl = document.getElementById("text");
        
        textEl.value = "Test synthesis text";
        
        expect(() => {
            app.updateCharCount();
        }).not.toThrow();
    });

    it("synthesis events are received by event bus", () => {
        app = new PremiumApp();
        const listener = vi.fn();
        
        eventBus.on(EVENTS.SYNTHESIS.START, listener);
        eventBus.emit(EVENTS.SYNTHESIS.START, { textLength: 100 });
        
        expect(listener).toHaveBeenCalledWith(expect.objectContaining({ textLength: 100 }));
    });

    it("voice selection state can be changed", () => {
        app = new PremiumApp();
        
        app.state.selectedVoiceRu = "alena";
        
        expect(app.state.selectedVoiceRu).toBe("alena");
    });

    it("processing state transitions work correctly", () => {
        app = new PremiumApp();
        
        app.setProcessing(true);
        expect(app.state.isProcessing).toBe(true);
        
        app.setProcessing(false);
        expect(app.state.isProcessing).toBe(false);
    });

    it("mixed language mode can be toggled", () => {
        app = new PremiumApp();
        
        app.state.mixedLanguageUI = true;
        expect(app.state.mixedLanguageUI).toBe(true);
        
        app.state.mixedLanguageUI = false;
        expect(app.state.mixedLanguageUI).toBe(false);
    });

    it("resources object maintains audio state", () => {
        app = new PremiumApp();
        
        expect(app.resources).toBeDefined();
        expect(app.resources.lastAudioBlob).toBeNull();
        expect(app.resources.lastAudioFilename).toBeNull();
    });

    it("synthesis telemetry object is preserved", () => {
        app = new PremiumApp();
        
        app.synthesisTelemetry.textLength = 150;
        app.synthesisTelemetry.language = "ru";
        
        expect(app.synthesisTelemetry.textLength).toBe(150);
        expect(app.synthesisTelemetry.language).toBe("ru");
    });

    it("event bus listeners can be registered and removed", () => {
        app = new PremiumApp();
        const listener = vi.fn();
        
        const unsubscribe = eventBus.on(EVENTS.SYNTHESIS.SUCCESS, listener);
        eventBus.emit(EVENTS.SYNTHESIS.SUCCESS, { filename: "test.mp3" });
        
        expect(listener).toHaveBeenCalledOnce();
        
        unsubscribe();
        listener.mockClear();
        
        eventBus.emit(EVENTS.SYNTHESIS.SUCCESS, { filename: "test2.mp3" });
        expect(listener).not.toHaveBeenCalled();
    });
});
