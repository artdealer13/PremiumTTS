// @vitest-environment jsdom
import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { renderPreflightPanel, collectPreflightWarnings } from "../../static/js/modules/preflight.js";
import { updateResultCard } from "../../static/js/modules/resultCard.js";
import ResultCardCoordinator from "../../static/js/coordinators/ResultCardCoordinator.js";

let PremiumApp;
let originalOnLineDescriptor;
const detectMixedLanguageContent = (text) => /[A-Za-z]/.test(text || "") && /[А-Яа-я]/.test(text || "");

describe("PremiumApp preflight panel integration", () => {
    beforeEach(async () => {
        document.body.innerHTML = `
            <textarea id="text"></textarea>
            <div id="preflightPanel" class="hidden" hidden>
                <ul id="preflightList"></ul>
            </div>
        `;
        globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__ = true;
        ({ PremiumApp } = await import("../../static/js/app.js"));
        originalOnLineDescriptor = Object.getOwnPropertyDescriptor(globalThis.navigator, "onLine");
    });

    afterEach(() => {
        if (originalOnLineDescriptor) {
            Object.defineProperty(globalThis.navigator, "onLine", originalOnLineDescriptor);
        }
        delete globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__;
        document.body.innerHTML = "";
        vi.restoreAllMocks();
    });

    function makeCtx(overrides = {}) {
        const ctx = {
            elements: {
                text: document.getElementById("text"),
                preflightPanel: document.getElementById("preflightPanel"),
                preflightList: document.getElementById("preflightList"),
            },
            state: {
                mixedLanguageUI: false,
                mixedLanguagePayload: false,
                selectedVoiceRu: "jane",
                selectedVoiceEn: "john",
                resultCardWarnings: { preflight: [], runtime: [] },
                ...overrides.state,
            },
        };

        ctx.stateManager = {
            get: (key) => ctx.state[key],
            set: (key, value) => {
                ctx.state[key] = value;
            },
        };
        ctx.safeGetState = (key, defaultValue = null) => {
            const value = ctx.state[key];
            return value == null ? defaultValue : value;
        };
        ctx.safeSetState = (key, value) => {
            ctx.state[key] = value;
        };
        ctx.resultCardCoordinator = new ResultCardCoordinator({
            app: ctx,
            stateManager: ctx.stateManager,
            elements: ctx.elements,
            resultCard: null,
            preflight: null,
            updateResultCardView: updateResultCard,
            collectPreflightWarningsView: collectPreflightWarnings,
            renderPreflightPanel,
            maxTextLength: 50_000,
            detectMixedLanguageContent,
        });

        ctx.collectPreflightWarnings = function collectPreflightWarningsProxy() {
            return PremiumApp.prototype.collectPreflightWarnings.call(this);
        };

        return ctx;
    }

    it("показывает предупреждение при длине текста больше 5000", () => {
        const ctx = makeCtx();
        ctx.elements.text.value = "а".repeat(5001);

        PremiumApp.prototype.updatePreflightPanel.call(ctx);

        expect(ctx.elements.preflightPanel.classList.contains("hidden")).toBe(false);
        expect(ctx.elements.preflightList.textContent).toMatch(/Большой текст/);
    });

    it("показывает предупреждение для mixed-текста без включенного mixed UI", () => {
        const ctx = makeCtx();
        ctx.elements.text.value = "Привет как дела сегодня and hello world";

        PremiumApp.prototype.updatePreflightPanel.call(ctx);

        expect(ctx.elements.preflightPanel.classList.contains("hidden")).toBe(false);
        expect(ctx.elements.preflightList.textContent).toMatch(/Смешанный режим/);
    });

    it("показывает предупреждение при mixed payload без EN голоса", () => {
        const ctx = makeCtx({
            state: {
                mixedLanguagePayload: true,
                selectedVoiceEn: "",
            },
        });
        ctx.elements.text.value = "Привет Hello";

        PremiumApp.prototype.updatePreflightPanel.call(ctx);

        expect(ctx.elements.preflightPanel.classList.contains("hidden")).toBe(false);
        expect(ctx.elements.preflightList.textContent).toMatch(/нужно выбрать оба голоса/);
    });

    it("показывает предупреждение при отсутствии сети", () => {
        Object.defineProperty(globalThis.navigator, "onLine", {
            configurable: true,
            get: () => false,
        });
        const ctx = makeCtx();
        ctx.elements.text.value = "Текст для синтеза";

        PremiumApp.prototype.updatePreflightPanel.call(ctx);

        expect(ctx.elements.preflightPanel.classList.contains("hidden")).toBe(false);
        expect(ctx.elements.preflightList.textContent).toMatch(/Нет подключения к интернету/);
    });
});
