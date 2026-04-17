import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import eventBus from "../../static/js/core/EventBus.js";

describe("EventBus core guards", () => {
    beforeEach(() => {
        eventBus.listeners.clear();
    });

    afterEach(() => {
        vi.restoreAllMocks();
        eventBus.listeners.clear();
    });

    it("keeps dispatching when one listener throws", () => {
        const first = vi.fn(() => {
            throw new Error("broken listener");
        });
        const second = vi.fn();
        const consoleSpy = vi.spyOn(console, "error").mockImplementation(() => {});

        eventBus.on("shield:test", first);
        eventBus.on("shield:test", second);
        eventBus.emit("shield:test", { ok: true });

        expect(first).toHaveBeenCalledOnce();
        expect(second).toHaveBeenCalledWith({ ok: true });
        expect(consoleSpy).toHaveBeenCalled();
    });

    it("unsubscribe returned by on removes the listener", () => {
        const listener = vi.fn();

        const off = eventBus.on("shield:off", listener);
        off();
        eventBus.emit("shield:off", { x: 1 });

        expect(listener).not.toHaveBeenCalled();
        expect(eventBus.listeners.has("shield:off")).toBe(false);
    });
});
