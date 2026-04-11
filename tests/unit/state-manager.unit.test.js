// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import stateManager from "../../static/js/core/StateManager.js";
import eventBus from "../../static/js/core/EventBus.js";
import { StateManager } from "../../static/js/core/StateManager.js";

describe("StateManager", () => {
    beforeEach(() => {
        localStorage.clear();
        // Reset state before each test
        stateManager.reset({
            selectedVoice: null,
            selectedVoiceRu: null,
            selectedVoiceEn: null,
            files: [],
            isOnline: true,
            isProcessing: false,
            currentLanguage: "ru-RU",
        });
    });

    afterEach(() => {
        eventBus.listeners.clear();
    });

    it("get() returns value by key", () => {
        stateManager.set("selectedVoice", "jane");
        expect(stateManager.get("selectedVoice")).toBe("jane");
    });

    it("set() updates value and emits state:key:change event", async () => {
        const listener = vi.fn();
        stateManager.subscribe("selectedVoice", listener);

        stateManager.set("selectedVoice", "john");

        await new Promise((resolve) => setTimeout(resolve, 0));
        expect(listener).toHaveBeenCalledWith({
            oldValue: null,
            newValue: "john",
        });
    });

    it("set() emits state:change event for any key", async () => {
        const listener = vi.fn();
        stateManager.onAnyChange(listener);

        stateManager.set("isOnline", false);

        await new Promise((resolve) => setTimeout(resolve, 0));
        expect(listener).toHaveBeenCalledWith({
            key: "isOnline",
            oldValue: true,
            newValue: false,
        });
    });

    it("set() skips update if value hasn't changed", () => {
        const listener = vi.fn();
        stateManager.subscribe("selectedVoice", listener);

        stateManager.set("selectedVoice", "jane");
        stateManager.set("selectedVoice", "jane"); // Same value

        // Listener should only be called once, not twice
        expect(listener).toHaveBeenCalledTimes(1);
    });

    it("getAll() returns copy of entire state", () => {
        stateManager.set("selectedVoice", "jane");
        stateManager.set("isOnline", false);

        const all = stateManager.getAll();
        expect(all.selectedVoice).toBe("jane");
        expect(all.isOnline).toBe(false);

        // Modifying returned object doesn't affect state
        all.selectedVoice = "john";
        expect(stateManager.get("selectedVoice")).toBe("jane");
    });

    it("update() sets multiple values and emits events for each", async () => {
        const listener = vi.fn();
        stateManager.onAnyChange(listener);

        stateManager.update({
            selectedVoice: "jane",
            isProcessing: true,
            currentLanguage: "en-US",
        });

        await new Promise((resolve) => setTimeout(resolve, 0));
        // Should emit 3 events
        expect(listener).toHaveBeenCalledTimes(3);
        expect(stateManager.get("selectedVoice")).toBe("jane");
        expect(stateManager.get("isProcessing")).toBe(true);
        expect(stateManager.get("currentLanguage")).toBe("en-US");
    });

    it("subscribe() returns unsubscribe function", async () => {
        const listener = vi.fn();
        const unsubscribe = stateManager.subscribe("files", listener);

        stateManager.set("files", ["file1.txt"]);

        await new Promise((resolve) => setTimeout(resolve, 0));
        expect(listener).toHaveBeenCalledTimes(1);

        // Unsubscribe
        unsubscribe();

        stateManager.set("files", ["file2.txt"]);

        await new Promise((resolve) => setTimeout(resolve, 0));
        // Should still be called only once
        expect(listener).toHaveBeenCalledTimes(1);
    });

    it("reset() clears state and emits state:reset event", async () => {
        const listener = vi.fn();
        eventBus.on("state:reset", listener);

        stateManager.set("selectedVoice", "jane");
        stateManager.reset({
            selectedVoice: null,
            isOnline: true,
        });

        await new Promise((resolve) => setTimeout(resolve, 0));
        expect(stateManager.get("selectedVoice")).toBe(null);
        expect(listener).toHaveBeenCalled();
    });

    it("multiple subscribers get notified independently", async () => {
        const listener1 = vi.fn();
        const listener2 = vi.fn();

        stateManager.subscribe("selectedVoice", listener1);
        stateManager.subscribe("selectedVoice", listener2);

        stateManager.set("selectedVoice", "jane");

        await new Promise((resolve) => setTimeout(resolve, 0));
        expect(listener1).toHaveBeenCalledTimes(1);
        expect(listener2).toHaveBeenCalledTimes(1);
    });

    it("set() persists selectedVoice with prefixed storage key", () => {
        const manager = new StateManager({
            selectedVoice: null,
            isProcessing: false,
        });

        manager.set("selectedVoice", "alysa");

        expect(localStorage.getItem("premium_tts_v1_selectedVoice")).toBe('"alysa"');
    });

    it("hydrates persisted value on init", () => {
        localStorage.setItem("premium_tts_v1_selectedVoice", JSON.stringify("alysa"));

        const manager = new StateManager({
            selectedVoice: null,
            isProcessing: false,
        });

        expect(manager.get("selectedVoice")).toBe("alysa");
    });

    it("does not persist non-persistent runtime state", () => {
        const manager = new StateManager({
            selectedVoice: null,
            isProcessing: false,
        });

        manager.set("isProcessing", true);

        expect(localStorage.getItem("premium_tts_v1_isProcessing")).toBe(null);
    });

    it("always resets isProcessing to false during hydration", () => {
        localStorage.setItem("premium_tts_v1_isProcessing", JSON.stringify(true));

        const manager = new StateManager({
            selectedVoice: null,
            isProcessing: false,
        });

        expect(manager.get("isProcessing")).toBe(false);
    });

    it("falls back to defaults and clears broken JSON", () => {
        localStorage.setItem("premium_tts_v1_selectedVoice", "{broken-json");

        const manager = new StateManager({
            selectedVoice: null,
            isProcessing: false,
        });

        expect(manager.get("selectedVoice")).toBe(null);
        expect(localStorage.getItem("premium_tts_v1_selectedVoice")).toBe(null);
    });

    it("keeps working when localStorage.setItem throws", () => {
        const setItemSpy = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
            throw new Error("Quota exceeded");
        });

        const manager = new StateManager({
            selectedVoice: null,
            isProcessing: false,
        });

        expect(() => manager.set("selectedVoice", "alysa")).not.toThrow();
        expect(manager.get("selectedVoice")).toBe("alysa");

        setItemSpy.mockRestore();
    });
});
