import { vi } from "vitest";
import { SynthesisModule } from "../../static/js/modules/synthesis.js";

export function setupSynthesisProgressDom() {
    document.body.innerHTML = `
        <div id="progressSection" class="hidden"></div>
        <div id="progressFill"></div>
        <span id="progressText"></span>
        <span id="estimatedTime"></span>
        <span id="currentChunk"></span>
        <span id="totalChunks"></span>
        <span id="progressPercent"></span>
        <input type="radio" name="outputType" value="combined" checked />
    `;
}

export function createSynthesisModule(overrides = {}) {
    const base = {
        api: {
            synthesizePremium: vi.fn().mockResolvedValue({
                blob: async () => new Blob(["x"], { type: "audio/mpeg" }),
                headers: { get: () => null },
            }),
            synthesizeReader: vi.fn(),
        },
        state: {
            mixedLanguagePayload: false,
            selectedVoice: "jane",
            selectedVoiceRu: "jane",
            selectedVoiceEn: "john",
            currentLanguage: "ru-RU",
            readerModeActive: false,
            isProcessing: false,
        },
        elements: {
            text: { value: "Привет" },
            format: { value: "mp3" },
            sampleRate: { value: "48000" },
            speed: { value: "1.0" },
            emotion: { value: "neutral" },
            style: { value: "default" },
            useSsml: { checked: false },
            progressSection: document.getElementById("progressSection"),
            progressPercent: document.getElementById("progressPercent"),
            currentChunk: document.getElementById("currentChunk"),
            totalChunks: document.getElementById("totalChunks"),
        },
        notify: { show: vi.fn() },
        resources: {},
        onDone: async () => {},
        onSetProcessing: vi.fn(),
    };

    return new SynthesisModule({
        ...base,
        ...overrides,
        state: { ...base.state, ...(overrides.state || {}) },
        elements: { ...base.elements, ...(overrides.elements || {}) },
    });
}
