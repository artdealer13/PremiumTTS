// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import eventBus from "../../static/js/core/EventBus.js";
import EVENTS from "../../static/js/core/Events.js";

describe("PremiumApp coordinator/event delegation guards", () => {
    let PremiumApp;

    beforeEach(async () => {
        globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__ = true;
        ({ PremiumApp } = await import("../../static/js/app.js"));
        eventBus.listeners.clear();
    });

    afterEach(() => {
        vi.restoreAllMocks();
        eventBus.listeners.clear();
        delete globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__;
    });

    it("setupSynthesisEventBindings subscribes once and reports synthesis_started", () => {
        const ctx = {
            _synthesisEventBindingsReady: false,
            reportFrontendEvent: vi.fn(),
        };

        PremiumApp.prototype.setupSynthesisEventBindings.call(ctx);
        PremiumApp.prototype.setupSynthesisEventBindings.call(ctx);

        eventBus.emit(EVENTS.SYNTHESIS.START, {
            requestId: "req-1",
            readerMode: true,
            textLength: 123,
        });

        expect(ctx.reportFrontendEvent).toHaveBeenCalledTimes(1);
        expect(ctx.reportFrontendEvent).toHaveBeenCalledWith({
            event: "synthesis_started",
            source: "browser",
            severity: "info",
            data: {
                requestId: "req-1",
                readerMode: true,
                textLength: 123,
            },
        });
    });
});
