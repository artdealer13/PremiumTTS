// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import ReaderCoordinator from "../../static/js/coordinators/ReaderCoordinator.js";

describe("PremiumApp.updateCharCount", () => {
    let PremiumApp;

    beforeEach(async () => {
        document.body.innerHTML = `
            <textarea id="text"></textarea>
            <div class="char-counter">
                <span id="charCount">0</span> / <span id="maxChars">0</span>
            </div>
        `;
        globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__ = true;
        ({ PremiumApp } = await import("../../static/js/app.js"));
    });

    afterEach(() => {
        delete globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__;
        vi.restoreAllMocks();
        document.body.innerHTML = "";
    });

    function makeCtx() {
        const ctx = {
            _charLimitWarned: false,
            notify: { show: vi.fn() },
            updateSynthesisHint: vi.fn(),
            updateReaderEntryState: vi.fn(),
            elements: {
                text: document.getElementById("text"),
                readerModeToggle: null,
            },
            stateManager: {
                get: vi.fn(() => false),
                set: vi.fn(),
            },
        };
        ctx.readerCoordinator = new ReaderCoordinator({
            app: ctx,
            stateManager: ctx.stateManager,
            elements: ctx.elements,
            notify: ctx.notify,
            maxTextLength: 50_000,
            detectMixedLanguageContent: () => false,
        });
        return ctx;
    }

    it("обновляет число символов и отображение лимита", () => {
        const ctx = makeCtx();
        const ta = document.getElementById("text");
        ta.value = "Привет";
        PremiumApp.prototype.updateCharCount.call(ctx);

        expect(document.getElementById("charCount").textContent).toBe("6");
        expect(document.getElementById("maxChars").textContent).toMatch(/50[\s\u00a0]?000/);
    });

    it("добавляет классы переполнения и предупреждение при превышении лимита", () => {
        const ctx = makeCtx();
        document.getElementById("text").value = "a".repeat(50_001);
        PremiumApp.prototype.updateCharCount.call(ctx);

        expect(document.getElementById("charCount").classList.contains("char-count--over")).toBe(true);
        expect(document.querySelector(".char-counter").classList.contains("char-counter--over")).toBe(
            true,
        );
        expect(ctx.notify.show).toHaveBeenCalledWith(
            expect.stringMatching(/лимита.*50000/),
            "warning",
        );
    });

    it("сбрасывает флаг предупреждения при возврате в лимит", () => {
        const ctx = makeCtx();
        const ta = document.getElementById("text");
        ta.value = "a".repeat(50_001);
        PremiumApp.prototype.updateCharCount.call(ctx);
        expect(ctx._charLimitWarned).toBe(true);

        ta.value = "ok";
        PremiumApp.prototype.updateCharCount.call(ctx);
        expect(ctx._charLimitWarned).toBe(false);
        expect(document.getElementById("charCount").classList.contains("char-count--over")).toBe(
            false,
        );
    });
});
