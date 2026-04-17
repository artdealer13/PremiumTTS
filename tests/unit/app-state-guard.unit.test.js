// @vitest-environment jsdom
/**
 * Regression guards: app.js state integrity.
 * Critical: catch state corruption, initialization failures, and missing defaults.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import eventBus from "../../static/js/core/EventBus.js";

describe("PremiumApp state integrity guards (regression)", () => {
    let PremiumApp;
    let app;

    beforeEach(async () => {
        // JSDOM setup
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

    it("initializes state with required fields", () => {
        app = new PremiumApp();
        
        expect(app.state).toBeDefined();
        expect(app.state.currentLanguage).toBeDefined();
        expect(app.state.mixedLanguageUI).toBeDefined();
        expect(app.state.readerModeActive).toBeDefined();
        expect(app.state.batchMode).toBeDefined();
        expect(app.state.isProcessing).toBe(false);
    });

    it("initializes frontendHealth tracking", () => {
        app = new PremiumApp();
        
        expect(app.frontendHealth).toBeDefined();
        expect(app.frontendHealth.broken).toBe(false);
        expect(app.frontendHealth.modules).toBeDefined();
    });

    it("maintains telemetry object structure", () => {
        app = new PremiumApp();
        
        expect(app.synthesisTelemetry).toHaveProperty("startedAt");
        expect(app.synthesisTelemetry).toHaveProperty("textLength");
        expect(app.synthesisTelemetry).toHaveProperty("language");
        expect(app.synthesisTelemetry).toHaveProperty("completed");
    });

    it("preserves resources object through lifecycle", () => {
        app = new PremiumApp();
        
        expect(app.resources).toBeDefined();
        expect(app.resources).toHaveProperty("readerPlayer");
        expect(app.resources).toHaveProperty("currentAudioUrl");
        expect(app.resources).toHaveProperty("lastAudioBlob");
    });

    it("never corrupts state with undefined keys", () => {
        app = new PremiumApp();
        
        for (const key of Object.keys(app.state)) {
            // State keys should not suddenly become undefined
            expect(app.state[key]).not.toBeUndefined();
        }
    });
});
