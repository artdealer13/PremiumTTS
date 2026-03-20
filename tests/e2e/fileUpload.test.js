// @vitest-environment jsdom
import fs from "node:fs";
import path from "node:path";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { SynthesisModule } from "../../static/js/modules/synthesis.js";

function buildModule() {
    document.body.innerHTML = `
        <textarea id="text"></textarea>
        <input id="textFile" type="file" />
        <button id="uploadBtn" type="button">Upload</button>
        <div id="fileUploadStatus"></div>
    `;

    const notify = { show: vi.fn() };
    const api = { synthesizePremium: vi.fn() };
    const state = {
        mixedLanguageMode: false,
        selectedVoice: "jane",
        selectedVoiceRu: "jane",
        selectedVoiceEn: "john",
        isProcessing: false,
        readerModeActive: false,
        currentLanguage: "ru-RU",
    };
    const elements = {
        text: document.getElementById("text"),
        format: { value: "mp3" },
        sampleRate: { value: "48000" },
        speed: { value: "1.0" },
        emotion: { value: "neutral" },
        style: { value: "default" },
        useSsml: { checked: false },
        outputType: { value: "combined" },
        fileName: { value: "" },
        progressSection: null,
        currentChunk: null,
        totalChunks: null,
        progressPercent: null,
    };

    return new SynthesisModule({
        api,
        state,
        elements,
        notify,
        resources: {},
        onDone: async () => {},
    });
}

describe("UI file upload", () => {
    beforeEach(() => {
        vi.restoreAllMocks();
    });

    it("happy path: selecting file updates textarea and status", async () => {
        const mod = buildModule();
        const fixturePath = path.resolve(process.cwd(), "tests/fixtures/sample.txt");
        const content = fs.readFileSync(fixturePath, "utf-8");
        const file = new File([content], "sample.txt", { type: "text/plain" });
        const input = document.getElementById("textFile");

        Object.defineProperty(input, "files", {
            value: [file],
            configurable: true,
        });
        input.dispatchEvent(new Event("change"));
        await Promise.resolve();

        expect(mod.elements.text.value).toContain("Тест загрузки файла");
        expect(document.getElementById("fileUploadStatus").textContent).toContain("sample.txt");
        expect(mod.notify.show).toHaveBeenCalledWith("Файл загружен: sample.txt", "success");
    });

    it("negative: submit without text shows validation error", async () => {
        const mod = buildModule();
        const event = { preventDefault: vi.fn() };

        await mod.handleSubmit(event);

        expect(event.preventDefault).toHaveBeenCalled();
        expect(mod.notify.show).toHaveBeenCalledWith("Введите текст для синтеза.", "error");
    });
});
