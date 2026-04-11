// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import api from "../../static/js/modules/api.js";

describe("PremiumApp boot stress scenarios", () => {
    let PremiumApp;

    beforeEach(async () => {
        globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__ = true;
        ({ PremiumApp } = await import("../../static/js/app.js"));
    });

    afterEach(() => {
        vi.restoreAllMocks();
        delete globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__;
    });

    it("runBootSequence keeps strict order: health -> voices -> files -> history -> status", async () => {
        const order = [];
        const getFilesSpy = vi.spyOn(api, "getFiles").mockImplementation(async () => {
            order.push("files");
            return [];
        });
        const getHistorySpy = vi.spyOn(api, "getHistory").mockImplementation(async () => {
            order.push("history-api");
            return { files: [] };
        });

        const ctx = {
            _bootSequencePromise: null,
            state: { isProcessing: false },
            setStatus: vi.fn((type, message) => order.push(`status:${type}:${message}`)),
            pingApiHealth: vi.fn(async () => order.push("health")),
            loadVoices: vi.fn(async () => order.push("voices")),
            refreshFrontendStatus: vi.fn(async () => order.push("status-refresh")),
            history: {
                loadAll: vi.fn(async () => order.push("history-render")),
            },
        };

        await PremiumApp.prototype.runBootSequence.call(ctx);

        expect(order).toEqual([
            "health",
            "voices",
            "files",
            "history-api",
            "history-render",
            "status-refresh",
            "status:idle:Готово к синтезу",
        ]);
        expect(getFilesSpy).toHaveBeenCalledWith({ silent: true });
        expect(getHistorySpy).toHaveBeenCalledWith({ silent: true });
    });

    it("when health fails permanently outside silent mode, user sees server unavailable status", async () => {
        vi.spyOn(api, "getHealth").mockRejectedValue(new TypeError("Failed to fetch"));

        const ctx = {
            frontendHealth: { lastHealthPing: null },
            _serverUnavailableToastShown: false,
            notify: { show: vi.fn() },
            renderHealthIndicatorUI: vi.fn(),
        };

        await PremiumApp.prototype.pingApiHealth.call(ctx, { silent: false });

        expect(ctx.frontendHealth.lastHealthPing).toEqual(
            expect.objectContaining({ ok: false }),
        );
        expect(ctx.notify.show).toHaveBeenCalledWith("Сервер недоступен", "error");
        expect(ctx.renderHealthIndicatorUI).toHaveBeenCalled();
    });
});
