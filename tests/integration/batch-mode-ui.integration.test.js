// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";

describe("PremiumApp batch mode UI (S5)", () => {
    let PremiumApp;

    beforeEach(async () => {
        document.body.innerHTML = `
            <textarea id="text"></textarea>
            <div id="batchFragmentCountWrap" class="hidden" hidden>
                <strong id="batchFragmentCount">0</strong>
            </div>
        `;
        globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__ = true;
        ({ PremiumApp } = await import("../../static/js/app.js"));
    });

    afterEach(() => {
        delete globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__;
        try {
            localStorage.removeItem("pref_batch_mode");
        } catch {
            /* ignore */
        }
        vi.restoreAllMocks();
        document.body.innerHTML = "";
    });

    function makeCtx(overrides = {}) {
        const text = document.getElementById("text");
        return {
            state: { batchMode: false, ...overrides.state },
            elements: {
                text,
                batchFragmentCountWrap: document.getElementById("batchFragmentCountWrap"),
                batchFragmentCount: document.getElementById("batchFragmentCount"),
                ...overrides.elements,
            },
            updateSynthesisHint: vi.fn(),
            ...overrides,
        };
    }

    it("updateBatchFragmentCountUI: режим выкл — обёртка скрыта", () => {
        const ctx = makeCtx({ state: { batchMode: false } });
        document.getElementById("text").value = "A\n---\nB";
        PremiumApp.prototype.updateBatchFragmentCountUI.call(ctx);
        const wrap = document.getElementById("batchFragmentCountWrap");
        expect(wrap.classList.contains("hidden")).toBe(true);
        expect(wrap.hasAttribute("hidden")).toBe(true);
    });

    it("updateBatchFragmentCountUI: режим вкл — считает фрагменты", () => {
        const ctx = makeCtx({ state: { batchMode: true } });
        document.getElementById("text").value = "Один\n---\nДва\n---\nТри";
        PremiumApp.prototype.updateBatchFragmentCountUI.call(ctx);
        const wrap = document.getElementById("batchFragmentCountWrap");
        expect(wrap.classList.contains("hidden")).toBe(false);
        expect(wrap.hasAttribute("hidden")).toBe(false);
        expect(document.getElementById("batchFragmentCount").textContent).toBe("3");
    });

    it("applyBatchMode сохраняет флаг и обновляет UI", () => {
        const ctx = makeCtx({
            state: { batchMode: false },
            elements: {
                text: document.getElementById("text"),
                batchFragmentCountWrap: document.getElementById("batchFragmentCountWrap"),
                batchFragmentCount: document.getElementById("batchFragmentCount"),
                batchModeCheckbox: { checked: false },
            },
        });
        document.getElementById("text").value = "x\n---\ny";
        ctx.syncBatchModeCheckboxFromState = PremiumApp.prototype.syncBatchModeCheckboxFromState.bind(
            ctx,
        );
        ctx.updateBatchFragmentCountUI = PremiumApp.prototype.updateBatchFragmentCountUI.bind(ctx);
        ctx.updateSynthesisHint = vi.fn();

        PremiumApp.prototype.applyBatchMode.call(ctx, true);

        expect(ctx.state.batchMode).toBe(true);
        expect(localStorage.getItem("pref_batch_mode")).toBe("1");
        expect(ctx.elements.batchModeCheckbox.checked).toBe(true);
        expect(document.getElementById("batchFragmentCount").textContent).toBe("2");
        expect(ctx.updateSynthesisHint).toHaveBeenCalled();
    });
});
