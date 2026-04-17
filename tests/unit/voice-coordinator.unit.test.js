// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import VoiceCoordinator from "../../static/js/coordinators/VoiceCoordinator.js";

function createStateManager(seed = {}) {
    const state = { ...seed };
    return {
        get: vi.fn((key) => state[key]),
        set: vi.fn((key, value) => {
            state[key] = value;
        }),
    };
}

describe("VoiceCoordinator regression guards", () => {
    let coordinator;
    let stateManager;
    let voicesRef;
    let voiceSelection;
    let api;
    let notify;
    let app;

    beforeEach(() => {
        document.body.innerHTML = `
            <div id="voiceLoadError" class="hidden"></div>
            <button id="retryVoicesBtn" class="hidden"></button>
        `;

        stateManager = createStateManager({
            voiceLoadAttempts: 0,
            voicesLoading: false,
            voicesLoadError: false,
            voicesFallbackActive: false,
        });
        voicesRef = { "ru-RU": [], "en-US": [] };
        voiceSelection = {
            ensureValidVoiceSelection: vi.fn(),
            renderVoiceSelects: vi.fn(),
            selectVoice: vi.fn(),
            selectVoiceRu: vi.fn(),
            selectVoiceEn: vi.fn(),
        };
        api = { getVoices: vi.fn() };
        notify = { show: vi.fn() };
        app = {
            state: { selectedVoice: null, currentLanguage: "ru-RU" },
            updateSynthesisHint: vi.fn(),
        };

        coordinator = new VoiceCoordinator({
            app: {
                stateManager,
                api,
                voiceSelection,
                notify,
                logFrontend: vi.fn(),
                frontendHealth: { modules: { voices: "ok" } },
                state: app.state,
                updateSynthesisHint: app.updateSynthesisHint,
            },
            voicesRef,
        });
    });

    afterEach(() => {
        vi.restoreAllMocks();
        document.body.innerHTML = "";
    });

    it("loads voices and renders valid selection", async () => {
        api.getVoices.mockResolvedValue({
            voices: {
                "ru-RU": { voices: [{ id: "marina", name: "Марина", gender: "female", tier: "premium" }] },
                "en-US": { voices: [{ id: "john", name: "John", gender: "male", tier: "standard" }] },
            },
        });

        await coordinator.loadVoices();

        expect(voicesRef["ru-RU"]).toHaveLength(1);
        expect(voicesRef["ru-RU"][0].id).toBe("marina");
        expect(voicesRef["en-US"]).toHaveLength(1);
        expect(stateManager.set).toHaveBeenCalledWith("voiceLoadAttempts", 0);
        expect(stateManager.set).toHaveBeenCalledWith("voicesLoading", false);
        expect(voiceSelection.ensureValidVoiceSelection).toHaveBeenCalled();
        expect(voiceSelection.renderVoiceSelects).toHaveBeenCalled();
        expect(app.state.selectedVoice).toBe("marina");
    });

    it("applies fallback voices after repeated load failure", async () => {
        stateManager.get.mockImplementation((key) => {
            if (key === "voiceLoadAttempts") return 1;
            return null;
        });
        api.getVoices.mockRejectedValue(new Error("timeout"));

        await coordinator.loadVoices();

        expect(stateManager.set).toHaveBeenCalledWith("voicesFallbackActive", true);
        expect(stateManager.set).toHaveBeenCalledWith("voicesLoading", false);
        expect(voicesRef["ru-RU"][0].id).toBe("marina");
        expect(voicesRef["en-US"][0].id).toBe("john");
        expect(notify.show).toHaveBeenCalled();
    });

    it("delegates voice selection methods to voiceSelection manager", () => {
        coordinator.selectVoice("jane");
        coordinator.selectVoiceRu("marina");
        coordinator.selectVoiceEn("john");

        expect(voiceSelection.selectVoice).toHaveBeenCalledWith("jane", undefined);
        expect(voiceSelection.selectVoiceRu).toHaveBeenCalledWith("marina", undefined);
        expect(voiceSelection.selectVoiceEn).toHaveBeenCalledWith("john", undefined);
    });
});
