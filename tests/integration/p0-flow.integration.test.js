// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { setupSynthesisProgressDom, createSynthesisModule } from "../helpers/p0.js";

describe("P0 integration flow", () => {
    beforeEach(() => {
        vi.restoreAllMocks();
        setupSynthesisProgressDom();
    });

    afterEach(() => {
        document.body.innerHTML = "";
    });

    it("синтез без текста -> notify error", async () => {
        const mod = createSynthesisModule({ elements: { text: { value: "" } } });
        await mod.handleSubmit({ preventDefault: vi.fn() });
        expect(mod.notify.show).toHaveBeenCalledWith("Введите текст для синтеза.", "error");
    });

    it("синтез без голоса -> notify error", async () => {
        const mod = createSynthesisModule({
            state: { selectedVoice: null },
            elements: { text: { value: "Тест" } },
        });
        await mod.handleSubmit({ preventDefault: vi.fn() });
        expect(mod.notify.show).toHaveBeenCalledWith("Выберите голос.", "error");
    });

    it("валидный сабмит -> включает processing и показывает прогресс", async () => {
        const onSetProcessing = vi.fn();
        const mod = createSynthesisModule({ onSetProcessing });
        await mod.handleSubmit({ preventDefault: vi.fn() });
        expect(onSetProcessing).toHaveBeenCalledWith(true);
    });
});
