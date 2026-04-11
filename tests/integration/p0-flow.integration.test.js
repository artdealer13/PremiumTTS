// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { setupSynthesisProgressDom, createSynthesisModule } from "../helpers/p0.js";
import eventBus from "../../static/js/core/EventBus.js";

describe("P0 integration flow", () => {
    beforeEach(() => {
        vi.restoreAllMocks();
        setupSynthesisProgressDom();
    });

    afterEach(() => {
        document.body.innerHTML = "";
    });

    it("синтез без текста -> synthesis:error event", async () => {
        const mod = createSynthesisModule({ elements: { text: { value: "" } } });
        const emitSpy = vi.spyOn(eventBus, "emit");
        await mod.handleSubmit({ preventDefault: vi.fn() });
        expect(emitSpy).toHaveBeenCalledWith(
            "synthesis:error",
            expect.objectContaining({
                message: "Введите текст для синтеза.",
                errorType: "validation",
            }),
        );
    });

    it("синтез без голоса -> synthesis:error event", async () => {
        const mod = createSynthesisModule({
            state: { selectedVoice: null },
            elements: { text: { value: "Тест" } },
        });
        const emitSpy = vi.spyOn(eventBus, "emit");
        await mod.handleSubmit({ preventDefault: vi.fn() });
        expect(emitSpy).toHaveBeenCalledWith(
            "synthesis:error",
            expect.objectContaining({
                message: "Выберите голос.",
                errorType: "validation",
            }),
        );
    });

    it("валидный сабмит -> включает processing и показывает прогресс", async () => {
        const onSetProcessing = vi.fn();
        const mod = createSynthesisModule({ onSetProcessing });
        await mod.handleSubmit({ preventDefault: vi.fn() });
        expect(onSetProcessing).toHaveBeenCalledWith(true);
    });
});
