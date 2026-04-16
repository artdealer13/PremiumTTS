// @vitest-environment jsdom
/**
 * UI-тест загрузки файла (jsdom).
 * Имитация Playwright: locator.setInputFiles(path) → задаём input.files и dispatch "change".
 * Логика синхронизирована с PremiumApp.setupUploadHandlers() (app.js).
 */
import fs from "node:fs";
import path from "node:path";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { waitFor } from "@testing-library/dom";
import { SynthesisModule } from "../../static/js/modules/synthesis.js";
import eventBus from "../../static/js/core/EventBus.js";

const TEXT_MAX_LENGTH = 50_000;
const MAX_FILE_UPLOAD_BYTES = 500 * 1024;

const FIXTURE = path.resolve(process.cwd(), "tests/fixtures/sample.txt");

/**
 * Аналог page.setInputFiles(selector, filePath) для unit/jsdom.
 */
function setInputFiles(inputEl, absolutePath) {
    const buf = fs.readFileSync(absolutePath);
    const name = path.basename(absolutePath);
    const file = new File([buf], name, { type: "text/plain" });
    Object.defineProperty(inputEl, "files", {
        value: [file],
        configurable: true,
    });
    inputEl.dispatchEvent(new Event("change", { bubbles: true }));
}

/**
 * Копия логики PremiumApp.setupUploadHandlers() для изолированного теста.
 */
function installUploadHandlers(ctx) {
    const { notify, log, updateCharCount, reader } = ctx;
    const uploadBtn = document.getElementById("uploadBtn");
    const fileInput = document.getElementById("textFile");
    const textEl = document.getElementById("text");
    if (!uploadBtn || !fileInput || !textEl) return;

    const setUploadLoading = (on) => {
        uploadBtn.disabled = Boolean(on);
        uploadBtn.classList.toggle("upload-btn--loading", Boolean(on));
        uploadBtn.setAttribute("aria-busy", on ? "true" : "false");
    };

    const finishRead = () => {
        setUploadLoading(false);
    };

    uploadBtn.addEventListener("click", () => {
        if (uploadBtn.disabled) return;
        log("file_upload_attempt", {
            element_id: "uploadBtn",
            text_len: (textEl.value || "").length,
            ts: Date.now(),
        });
        fileInput.click();
    });

    fileInput.addEventListener("change", (e) => {
        const file = e.target?.files?.[0];
        if (!file) return;

        if (file.size > MAX_FILE_UPLOAD_BYTES) {
            notify.show("Файл слишком большой (макс. 500 КБ)", "error");
            log("file_upload_rejected", {
                name: file.name,
                reason: "file_too_large",
                size: file.size,
                ts: Date.now(),
            });
            fileInput.value = "";
            return;
        }

        const ext = (file.name.split(".").pop() || "").toLowerCase();
        const allowed = ["txt", "srt", "ssml", "xml", "md"];
        if (!allowed.includes(ext)) {
            notify.show("Неподдерживаемый формат (нужны .txt, .srt, .ssml, .xml, .md)", "warning");
            log("file_upload_rejected", {
                name: file.name,
                ext,
                reason: "unsupported_extension",
                ts: Date.now(),
            });
            fileInput.value = "";
            return;
        }

        setUploadLoading(true);

        const fr = new FileReader();
        fr.onload = (ev) => {
            try {
                const content = typeof ev.target?.result === "string" ? ev.target.result : "";
                textEl.value = content;
                textEl.dispatchEvent(new Event("input", { bubbles: true }));
                updateCharCount();
                reader?.updatePreview?.();

                const statusEl = document.getElementById("fileUploadStatus");
                if (statusEl) statusEl.textContent = `Файл: ${file.name}`;
                notify.show(`Файл загружен: ${file.name}`, "success");

                log("file_loaded", {
                    name: file.name,
                    size: file.size,
                    type: file.type || "text/plain",
                    text_len: content.length,
                    ts: Date.now(),
                });
            } finally {
                finishRead();
            }
        };
        fr.onerror = () => {
            notify.show("Не удалось прочитать файл", "error");
            log("file_load_error", { name: file.name, size: file.size, ts: Date.now() });
            finishRead();
        };

        fr.readAsText(file, "UTF-8");
        fileInput.value = "";
    });
}

function mountUploadDom() {
    document.body.innerHTML = `
        <textarea id="text"></textarea>
        <input id="textFile" type="file" accept=".txt,.srt,.ssml,.xml,.md" class="hidden" />
        <button type="button" id="uploadBtn">Загрузить файл</button>
        <span id="fileUploadStatus"></span>
        <span id="charCount">0</span>
        <span id="maxChars"></span>
        <div class="length-bar" id="lengthBar"></div>
    `;
}

function updateCharCountFromDom() {
    const textEl = document.getElementById("text");
    const charCount = document.getElementById("charCount");
    const maxCharsEl = document.getElementById("maxChars");
    const lengthBar = document.getElementById("lengthBar");
    if (!textEl || !charCount || !lengthBar) return;
    const max = TEXT_MAX_LENGTH;
    const len = (textEl.value || "").length;
    const pct = Math.min((len / max) * 100, 100);
    if (maxCharsEl) maxCharsEl.textContent = String(max);
    charCount.textContent = String(len);
    lengthBar.style.width = `${Math.min(pct, 100)}%`;
}

describe("UI file upload (e2e jsdom)", () => {
    beforeEach(() => {
        vi.restoreAllMocks();
    });

    it("happy path: setInputFiles(sample.txt) заполняет textarea и статус", async () => {
        mountUploadDom();
        const log = vi.fn();
        const notify = { show: vi.fn() };
        installUploadHandlers({
            notify,
            log,
            updateCharCount: updateCharCountFromDom,
            reader: { updatePreview: vi.fn() },
        });

        const input = document.querySelector('input[type="file"]');
        expect(input).toBeTruthy();

        setInputFiles(input, FIXTURE);

        await waitFor(() => {
            expect(document.getElementById("text").value).toContain("Тест загрузки файла");
        });
        expect(document.getElementById("fileUploadStatus").textContent).toContain("sample.txt");
        expect(notify.show).toHaveBeenCalledWith("Файл загружен: sample.txt", "success");
    });

    it("отклоняет неподдерживаемое расширение", () => {
        mountUploadDom();
        const log = vi.fn();
        const notify = { show: vi.fn() };
        installUploadHandlers({
            notify,
            log,
            updateCharCount: updateCharCountFromDom,
            reader: { updatePreview: vi.fn() },
        });

        const input = document.getElementById("textFile");
        const bad = new File([Buffer.from("x")], "x.docx", { type: "application/vnd..." });
        Object.defineProperty(input, "files", { value: [bad], configurable: true });
        input.dispatchEvent(new Event("change", { bubbles: true }));

        expect(notify.show).toHaveBeenCalledWith(
            "Неподдерживаемый формат (нужны .txt, .srt, .ssml, .xml, .md)",
            "warning",
        );
    });

    it("негативный: синтез без текста — ошибка валидации", async () => {
        const notify = { show: vi.fn() };
        const mod = new SynthesisModule({
            api: { synthesizePremium: vi.fn() },
            state: {
                mixedLanguagePayload: false,
                mixedLanguageUI: false,
                selectedVoice: "jane",
                selectedVoiceRu: "jane",
                selectedVoiceEn: "john",
                isProcessing: false,
                readerModeActive: false,
                currentLanguage: "ru-RU",
            },
            elements: {
                text: { value: "" },
                format: { value: "mp3" },
                sampleRate: { value: "48000" },
                speed: { value: "1.0" },
                emotion: { value: "neutral" },
                style: { value: "default" },
                useSsml: { checked: false },
            },
            notify,
            resources: {},
            onDone: async () => {},
        });
        
        // Subscribe to synthesis:error event and forward to notify
        eventBus.on("synthesis:error", (payload) => {
            if (payload.errorType === "validation") {
                notify.show(payload.message, "error");
            }
        });
        
        const event = { preventDefault: vi.fn() };

        await mod.handleSubmit(event);

        expect(event.preventDefault).toHaveBeenCalled();
        expect(mod.notify.show).toHaveBeenCalledWith("Введите текст для синтеза.", "error");
        
        eventBus.listeners.clear();
    });
});
