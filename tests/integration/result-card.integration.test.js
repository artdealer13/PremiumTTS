// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import SynthesisCoordinator from "../../static/js/coordinators/SynthesisCoordinator.js";
import ResultCardCoordinator from "../../static/js/coordinators/ResultCardCoordinator.js";
import { updateResultCard } from "../../static/js/modules/resultCard.js";
import { collectPreflightWarnings, renderPreflightPanel } from "../../static/js/modules/preflight.js";

let PremiumApp;

describe("PremiumApp result card integration", () => {
    beforeEach(async () => {
        document.body.innerHTML = `
            <select id="format"><option value="mp3" selected>MP3</option></select>
            <div id="resultCardStatus" class="synthesis-result-card__status synthesis-result-card__status--idle">idle</div>
            <span id="resultCardVoice"></span>
            <span id="resultCardLanguage"></span>
            <span id="resultCardFormat"></span>
            <p id="resultCardMessage"></p>
            <div id="partialSynthesisBadge" class="hidden" hidden></div>
            <div id="partialSynthesisDetails" class="hidden" hidden></div>
            <button id="partialSynthesisDetailsToggle" class="hidden" hidden></button>
        `;
        globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__ = true;
        ({ PremiumApp } = await import("../../static/js/app.js"));
    });

    afterEach(() => {
        delete globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__;
        document.body.innerHTML = "";
        vi.restoreAllMocks();
    });

    function makeCtx(overrides = {}) {
        const ctx = {
            elements: {
                format: document.getElementById("format"),
                resultCardStatus: document.getElementById("resultCardStatus"),
                resultCardVoice: document.getElementById("resultCardVoice"),
                resultCardLanguage: document.getElementById("resultCardLanguage"),
                resultCardFormat: document.getElementById("resultCardFormat"),
                resultCardMessage: document.getElementById("resultCardMessage"),
                audioSection: document.createElement("section"),
                audioPlayer: document.createElement("audio"),
                audioFileName: document.createElement("span"),
                audioDownloadBtn: document.createElement("a"),
                audioFileSize: document.createElement("span"),
                ...overrides.elements,
            },
            state: {
                currentLanguage: "ru-RU",
                mixedLanguagePayload: false,
                selectedVoice: "jane",
                selectedVoiceRu: "jane",
                selectedVoiceEn: "john",
                mixedLanguageUI: false,
                resultCardWarnings: { preflight: [], runtime: [] },
                ...overrides.state,
            },
            synthesisTelemetry: { completed: false },
            frontendHealth: { lastSynthesisError: null },
            eventBus: { on: vi.fn(() => () => {}), emit: vi.fn() },
            renderHealthIndicatorUI: vi.fn(),
            setStatus: vi.fn(),
            updateSynthesisHint: vi.fn(),
            setResultRuntimeWarnings: vi.fn(),
            safeGetState: (key, defaultValue = null) => {
                const value = ctx.state[key];
                return value == null ? defaultValue : value;
            },
            safeSetState: (key, value) => {
                ctx.state[key] = value;
            },
            updateResultCard: PremiumApp.prototype.updateResultCard,
            updatePartialSynthesisBadge: PremiumApp.prototype.updatePartialSynthesisBadge,
            onSynthesisSuccess: PremiumApp.prototype.onSynthesisSuccess,
            onSynthesisError: PremiumApp.prototype.onSynthesisError,
        };
        ctx.stateManager = {
            get: (key) => ctx.state[key],
            set: (key, value) => {
                ctx.state[key] = value;
            },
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
            detectMixedLanguageContent: (text) => /[A-Za-z]/.test(text) && /[А-Яа-я]/.test(text),
        });
        ctx.synthesisCoordinator = new SynthesisCoordinator({ app: ctx });
        return ctx;
    }

    it("переводит карточку в idle состояние", () => {
        const ctx = makeCtx();

        PremiumApp.prototype.updateResultCard.call(ctx, { status: "idle", message: "Ожидание синтеза" });

        expect(ctx.elements.resultCardStatus.textContent).toBe("Ожидание");
        expect(ctx.elements.resultCardStatus.classList.contains("synthesis-result-card__status--idle")).toBe(true);
        expect(ctx.elements.resultCardMessage.textContent).toBe("Ожидание синтеза");
    });

    it("переводит карточку в processing состояние", () => {
        const ctx = makeCtx();

        PremiumApp.prototype.updateResultCard.call(ctx, { status: "processing", message: "Идёт синтез" });

        expect(ctx.elements.resultCardStatus.textContent).toBe("Синтез");
        expect(ctx.elements.resultCardStatus.classList.contains("synthesis-result-card__status--processing")).toBe(true);
        expect(ctx.elements.resultCardMessage.textContent).toBe("Идёт синтез");
    });

    it("onSynthesisSuccess выставляет success в карточке", () => {
        const ctx = makeCtx();

        PremiumApp.prototype.onSynthesisSuccess.call(ctx);

        expect(ctx.renderHealthIndicatorUI).toHaveBeenCalled();
        expect(ctx.setStatus).toHaveBeenCalledWith("success", "Готово!");
        expect(ctx.elements.resultCardStatus.textContent).toBe("Готово");
        expect(ctx.elements.resultCardStatus.classList.contains("synthesis-result-card__status--success")).toBe(true);
        expect(ctx.elements.resultCardMessage.textContent).toBe("Синтез завершён успешно");
    });

    it("onSynthesisError выставляет error в карточке", () => {
        const ctx = makeCtx();

        PremiumApp.prototype.onSynthesisError.call(ctx, "Сеть недоступна");

        expect(ctx.renderHealthIndicatorUI).toHaveBeenCalled();
        expect(ctx.setStatus).toHaveBeenCalledWith("error", "Ошибка: Сеть недоступна");
        expect(ctx.elements.resultCardStatus.textContent).toBe("Ошибка");
        expect(ctx.elements.resultCardStatus.classList.contains("synthesis-result-card__status--error")).toBe(true);
        expect(ctx.elements.resultCardMessage.textContent).toBe("Сеть недоступна");
    });

    it("updatePartialSynthesisBadge переключает карточку в partial", () => {
        const ctx = makeCtx();

        PremiumApp.prototype.updatePartialSynthesisBadge.call(ctx, true, "1 из 3 сегментов");

        expect(document.getElementById("partialSynthesisBadge").classList.contains("hidden")).toBe(false);
        expect(ctx.elements.resultCardStatus.textContent).toBe("Частично");
        expect(ctx.elements.resultCardStatus.classList.contains("synthesis-result-card__status--partial")).toBe(true);
        expect(ctx.elements.resultCardMessage.textContent).toBe("1 из 3 сегментов");
    });
});
