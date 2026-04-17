// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import SynthesisCoordinator from "../../static/js/coordinators/SynthesisCoordinator.js";
import EVENTS from "../../static/js/core/Events.js";

function createMockEventBus() {
    const listeners = new Map();
    return {
        on: vi.fn((eventName, listener) => {
            if (!listeners.has(eventName)) listeners.set(eventName, []);
            listeners.get(eventName).push(listener);
            return () => {
                const bucket = listeners.get(eventName) || [];
                const idx = bucket.indexOf(listener);
                if (idx >= 0) bucket.splice(idx, 1);
            };
        }),
        emit: vi.fn((eventName, payload) => {
            const bucket = listeners.get(eventName) || [];
            for (const listener of bucket) listener(payload);
        }),
    };
}

function createStateManager(seed = {}) {
    const state = { ...seed };
    return {
        get: vi.fn((key) => state[key]),
        set: vi.fn((key, value) => {
            state[key] = value;
        }),
    };
}

describe("SynthesisCoordinator regression guards", () => {
    let eventBus;
    let app;
    let coordinator;
    let deps;

    beforeEach(() => {
        vi.useFakeTimers();
        eventBus = createMockEventBus();
        const stateManager = createStateManager({ isProcessing: false });
        deps = {
            notify: { show: vi.fn() },
            elements: { text: { value: "" }, ttsForm: { requestSubmit: vi.fn() } },
            resources: { currentController: { abort: vi.fn() } },
            synthesisTelemetry: { completed: false, startedAt: 1 },
            frontendHealth: {},
            synthesisModule: { handleSubmit: vi.fn().mockResolvedValue(undefined) },
            updateSynthesisButtonState: vi.fn(),
            setStatus: vi.fn(),
            updateSynthesisHint: vi.fn(),
            updateResultCard: vi.fn(),
            setResultRuntimeWarnings: vi.fn(),
            safeGetState: vi.fn(() => ({ preflight: [], runtime: [] })),
            safeSetState: vi.fn(),
            renderHealthIndicatorUI: vi.fn(),
            updatePartialSynthesisBadge: vi.fn(),
            clearSynthesisStarted: vi.fn(),
            reportFrontendEvent: vi.fn(),
            history: { loadAll: vi.fn() },
            updateCharCount: vi.fn(),
        };

        app = {
            eventBus,
            stateManager,
            notify: deps.notify,
            elements: deps.elements,
            resources: deps.resources,
            synthesisTelemetry: deps.synthesisTelemetry,
            frontendHealth: deps.frontendHealth,
            updateSynthesisButtonState: deps.updateSynthesisButtonState,
            setStatus: deps.setStatus,
            updateSynthesisHint: deps.updateSynthesisHint,
            updateResultCard: deps.updateResultCard,
            setResultRuntimeWarnings: deps.setResultRuntimeWarnings,
            safeGetState: deps.safeGetState,
            safeSetState: deps.safeSetState,
            renderHealthIndicatorUI: deps.renderHealthIndicatorUI,
            updatePartialSynthesisBadge: deps.updatePartialSynthesisBadge,
            clearSynthesisStarted: deps.clearSynthesisStarted,
            reportFrontendEvent: deps.reportFrontendEvent,
            history: deps.history,
            updateCharCount: deps.updateCharCount,
        };

        coordinator = new SynthesisCoordinator({
            app,
            synthesisModule: deps.synthesisModule,
        });
    });

    afterEach(() => {
        coordinator.dispose();
        vi.useRealTimers();
        vi.restoreAllMocks();
    });

    it("handles synthesis success event and updates UI state", () => {
        eventBus.emit(EVENTS.SYNTHESIS.SUCCESS, {});

        expect(deps.setStatus).toHaveBeenCalledWith("success", "Готово!");
        expect(deps.updateResultCard).toHaveBeenCalledWith({
            status: "success",
            message: "Синтез завершён успешно",
        });
        expect(deps.setResultRuntimeWarnings).toHaveBeenCalledWith([]);
        expect(deps.renderHealthIndicatorUI).toHaveBeenCalled();

        vi.advanceTimersByTime(2000);
        expect(deps.setStatus).toHaveBeenCalledWith("idle", "");
    });

    it("handles synthesis error event and reports frontend failure", () => {
        eventBus.emit(EVENTS.SYNTHESIS.ERROR, { message: "network down", code: 503, aborted: false });

        expect(deps.setResultRuntimeWarnings).toHaveBeenCalledWith(["network down"]);
        expect(deps.setStatus).toHaveBeenCalledWith("error", "Ошибка: network down");
        expect(deps.updateResultCard).toHaveBeenCalledWith({ status: "error", message: "network down" });
        expect(deps.reportFrontendEvent).toHaveBeenCalledWith({
            event: "synthesis_failed",
            severity: "error",
            data: { message: "network down", code: 503 },
        });
    });

    it("ignores aborted synthesis error payload", () => {
        eventBus.emit(EVENTS.SYNTHESIS.ERROR, { message: "aborted", aborted: true });

        expect(deps.setStatus).not.toHaveBeenCalledWith("error", expect.any(String));
        expect(deps.reportFrontendEvent).not.toHaveBeenCalled();
    });

    it("delegates startSynthesis to synthesis module when event is provided", async () => {
        const event = { preventDefault: vi.fn() };

        await coordinator.startSynthesis("Новый текст", { event });

        expect(deps.elements.text.value).toBe("Новый текст");
        expect(deps.updateCharCount).toHaveBeenCalled();
        expect(deps.synthesisModule.handleSubmit).toHaveBeenCalledWith(event);
    });

    it("emits partial synthesis event only when active", () => {
        coordinator.handlePartialSynthesisUi({ active: true, message: "1/2" });
        coordinator.handlePartialSynthesisUi({ active: false, message: "" });

        expect(deps.updatePartialSynthesisBadge).toHaveBeenCalledWith(true, "1/2");
        expect(eventBus.emit).toHaveBeenCalledWith("synthesis:partial", expect.objectContaining({ message: "1/2" }));
        expect(
            eventBus.emit.mock.calls.filter(([eventName]) => eventName === "synthesis:partial").length,
        ).toBe(1);
    });

    it("handleSynthesisDone resets telemetry and refreshes history", () => {
        coordinator.handleSynthesisDone();

        expect(deps.clearSynthesisStarted).toHaveBeenCalled();
        expect(deps.history.loadAll).toHaveBeenCalled();
        expect(deps.updateCharCount).toHaveBeenCalled();
        expect(deps.synthesisTelemetry.startedAt).toBeNull();
    });
});
