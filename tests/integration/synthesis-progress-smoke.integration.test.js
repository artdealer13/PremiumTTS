// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { SynthesisModule } from "../../static/js/modules/synthesis.js";

function mountProgressDom() {
    document.body.innerHTML = `
        <div id="progressSection" class="hidden"></div>
        <div class="progress-bar"><div id="progressFill"></div></div>
        <span id="progressText"></span>
        <span id="estimatedTime"></span>
        <span id="currentChunk">0</span>
        <span id="totalChunks">0</span>
        <span id="progressPercent">0%</span>
    `;
}

function createModule() {
    return new SynthesisModule({
        api: {},
        state: {
            mixedLanguagePayload: false,
            mixedLanguageMode: false,
            selectedVoice: "jane",
            selectedVoiceRu: "jane",
            selectedVoiceEn: "john",
            currentLanguage: "ru-RU",
            isProcessing: false,
        },
        elements: {
            progressSection: document.getElementById("progressSection"),
            progressPercent: document.getElementById("progressPercent"),
            currentChunk: document.getElementById("currentChunk"),
            totalChunks: document.getElementById("totalChunks"),
        },
        resources: {},
        notify: { show: vi.fn() },
    });
}

describe("Synthesis progress smoke", () => {
    const OriginalEventSource = globalThis.EventSource;

    beforeEach(() => {
        mountProgressDom();
        vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    });

    afterEach(() => {
        globalThis.EventSource = OriginalEventSource;
        vi.useRealTimers();
        vi.restoreAllMocks();
        document.body.innerHTML = "";
    });

    it("shows realtime progress line in expected format", () => {
        const module = createModule();

        module.showProgress(1);
        module.applyRealtimeProgress({
            progress: 42,
            seconds_elapsed: 12,
            estimated_remaining: 18,
            chunk_done: 1,
            total_chunks: 1,
        });

        expect(document.getElementById("progressPercent").textContent).toBe("42%");
        expect(document.getElementById("progressText").textContent).toBe(
            "Синтез... 42% • 12 сек • ~18 сек осталось • 1/1 фрагмент",
        );
    });

    it("fades out progress section smoothly at 100%", async () => {
        const module = createModule();
        const section = document.getElementById("progressSection");

        module.showProgress(1);
        module.updateProgress(100, "Готово!", 1);
        module.hideProgress();

        expect(section.classList.contains("hidden")).toBe(false);
        expect(section.classList.contains("progress-section--fadeout")).toBe(true);

        await vi.advanceTimersByTimeAsync(260);

        expect(section.classList.contains("hidden")).toBe(true);
        expect(section.classList.contains("progress-section--fadeout")).toBe(false);
    });

    it("retries SSE after transient onerror", async () => {
        const instances = [];
        globalThis.EventSource = vi.fn((url) => {
            const src = {
                url,
                addEventListener: vi.fn(),
                close: vi.fn(),
                onerror: null,
            };
            instances.push(src);
            return src;
        });

        const module = createModule();
        module.startProgressStream("req-smoke", 1);

        expect(globalThis.EventSource).toHaveBeenCalledTimes(1);
        instances[0].onerror?.();

        await vi.advanceTimersByTimeAsync(140);

        expect(globalThis.EventSource).toHaveBeenCalledTimes(2);
    });
});
