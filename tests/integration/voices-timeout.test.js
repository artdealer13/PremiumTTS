// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import api from "../../static/js/modules/api.js";

describe("loadVoices timeout/retry/fallback", () => {
    let PremiumApp;

    beforeEach(async () => {
        document.body.innerHTML = `
            <div id="voiceLoadError" class="hidden"></div>
            <button id="retryVoicesBtn" class="hidden"></button>
            <select id="voiceSelectRu"></select>
            <select id="voiceSelectEn"></select>
        `;
        globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__ = true;
        ({ PremiumApp } = await import("../../static/js/app.js"));
    });

    afterEach(() => {
        vi.restoreAllMocks();
        delete globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__;
        document.body.innerHTML = "";
    });

    function makeContext() {
        const ctx = {
            state: {
                voicesLoading: false,
                voicesLoadError: false,
                voicesFallbackActive: false,
                voiceLoadAttempts: 0,
                currentLanguage: "ru-RU",
                selectedVoice: null,
                selectedVoiceRu: null,
                selectedVoiceEn: null,
                mixedLanguageUI: false,
            },
            frontendHealth: { modules: { voices: "ok" } },
            elements: {
                voiceSelectRu: document.getElementById("voiceSelectRu"),
                voiceSelectEn: document.getElementById("voiceSelectEn"),
                voiceSelectEnWrap: null,
                headerEnToggle: null,
            },
            notify: { show: vi.fn() },
            logFrontend: vi.fn(),
            ensureValidVoiceSelection: PremiumApp.prototype.ensureValidVoiceSelection,
            renderVoiceSelects: PremiumApp.prototype.renderVoiceSelects,
            renderVoices() {
                PremiumApp.prototype.renderVoiceSelects.call(this);
            },
            showVoiceLoadError: PremiumApp.prototype.showVoiceLoadError,
            applyFallbackVoices: PremiumApp.prototype.applyFallbackVoices,
            loadVoices: PremiumApp.prototype.loadVoices,
        };
        return ctx;
    }

    it("API таймаут -> показывает ошибку и retry", async () => {
        vi.spyOn(api, "getVoices").mockRejectedValue(new DOMException("Aborted", "AbortError"));
        const ctx = makeContext();

        await PremiumApp.prototype.loadVoices.call(ctx);

        expect(ctx.state.voicesLoadError).toBe(true);
        expect(document.getElementById("voiceLoadError")?.classList.contains("hidden")).toBe(false);
        expect(document.getElementById("retryVoicesBtn")?.classList.contains("hidden")).toBe(false);
    });

    it("после 2 неудачных попыток включает fallback голоса", async () => {
        vi.spyOn(api, "getVoices").mockRejectedValue(new DOMException("Aborted", "AbortError"));
        const ctx = makeContext();

        await PremiumApp.prototype.loadVoices.call(ctx);
        await PremiumApp.prototype.loadVoices.call(ctx);

        expect(ctx.state.voicesFallbackActive).toBe(true);
        expect(document.getElementById("voiceSelectRu")?.innerHTML).toContain("Голоса по умолчанию");
    });
});
