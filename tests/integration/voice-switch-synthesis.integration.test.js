// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { setupSynthesisProgressDom, createSynthesisModule } from "../helpers/p0.js";

function getLastSynthFormData(apiMock) {
    const firstCallArgs = apiMock.mock.calls[0] || [];
    return firstCallArgs[0];
}

describe("Voice switch smoke path", () => {
    beforeEach(() => {
        setupSynthesisProgressDom();
    });

    afterEach(() => {
        vi.restoreAllMocks();
        document.body.innerHTML = "";
    });

    it("voice change before submit uses the new selected voice in synthesis payload", async () => {
        const synthesizePremium = vi.fn().mockResolvedValue({
            blob: async () => new Blob(["ok"], { type: "audio/mpeg" }),
            headers: { get: () => null },
        });

        const module = createSynthesisModule({
            api: {
                synthesizePremium,
                synthesizeReader: vi.fn(),
            },
            state: {
                selectedVoice: "jane",
                currentLanguage: "ru-RU",
                mixedLanguagePayload: false,
            },
        });

        module.state.selectedVoice = "marina";
        await module.handleSubmit({ preventDefault: vi.fn() });

        expect(synthesizePremium).toHaveBeenCalledTimes(1);
        const payload = getLastSynthFormData(synthesizePremium);
        expect(payload.get("voice")).toBe("marina");
        expect(payload.get("language")).toBe("ru-RU");
    });
});
