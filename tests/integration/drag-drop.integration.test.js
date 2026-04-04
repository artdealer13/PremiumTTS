// @vitest-environment jsdom
/**
 * Интеграция с `static/js/modules/dragDrop.js`.
 * Оверлей создаётся в `installGlobalDragDrop` (класс `.sprint4-drag-overlay`, видимость через `.is-active`),
 * а не через статический `#dropOverlay` в разметке.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { waitFor } from "@testing-library/dom";
import { installGlobalDragDrop } from "../../static/js/modules/dragDrop.js";

/**
 * `installGlobalDragDrop` читает только `e.dataTransfer.files[0]` / `e.clipboardData.files`.
 * Не используем `new DataTransfer()` — в Vitest/jsdom конструктор часто сломан или из другого realm.
 */
function dispatchDrop(file) {
    const dropEvent = new Event("drop", { bubbles: true, cancelable: true });
    Object.defineProperty(dropEvent, "dataTransfer", {
        value: { files: [file] },
        enumerable: true,
    });
    document.dispatchEvent(dropEvent);
}

function getOverlay() {
    return document.querySelector(".sprint4-drag-overlay");
}

function dispatchPaste(textarea, clipboardData) {
    const ev = new Event("paste", { bubbles: true, cancelable: true });
    Object.defineProperty(ev, "clipboardData", { value: clipboardData, enumerable: true });
    textarea.dispatchEvent(ev);
    return ev;
}

describe("installGlobalDragDrop", () => {
    let app;

    beforeEach(() => {
        document.body.innerHTML = `<textarea id="text"></textarea>`;
        app = {
            notify: { show: vi.fn() },
            updateCharCount: vi.fn(),
            reader: { updatePreview: vi.fn() },
        };
        installGlobalDragDrop(app);
    });

    afterEach(() => {
        document.body.innerHTML = "";
        vi.restoreAllMocks();
    });

    it("drop .txt → содержимое в #text.value", async () => {
        const file = new File(["hello"], "test.txt", { type: "text/plain" });
        dispatchDrop(file);
        const textEl = document.getElementById("text");
        await waitFor(() => {
            expect(textEl.value).toBe("hello");
        });
        expect(app.notify.show).toHaveBeenCalledWith("Файл загружен: test.txt", "success");
        expect(app.updateCharCount).toHaveBeenCalled();
        expect(app.reader.updatePreview).toHaveBeenCalled();
    });

    it("drop .png → toast «Поддерживаются только текстовые файлы»", () => {
        const file = new File([""], "x.png", { type: "image/png" });
        dispatchDrop(file);
        expect(app.notify.show).toHaveBeenCalledWith("Поддерживаются только текстовые файлы", "warning");
    });

    it("drop файл > 500KB → toast «Файл слишком большой (макс. 500 КБ)»", () => {
        const big = new Uint8Array(500 * 1024 + 1);
        const file = new File([big], "big.txt", { type: "text/plain" });
        dispatchDrop(file);
        expect(app.notify.show).toHaveBeenCalledWith("Файл слишком большой (макс. 500 КБ)", "error");
    });

    it("paste только текст — не перехватывается (defaultPrevented === false)", () => {
        const textEl = document.getElementById("text");
        const ev = dispatchPaste(textEl, { files: [] });
        expect(ev.defaultPrevented).toBe(false);
        expect(app.notify.show).not.toHaveBeenCalled();
    });

    it("paste файла из буфера — как drop: текст в #text", async () => {
        const textEl = document.getElementById("text");
        const file = new File(["paste-data"], "clip.txt", { type: "text/plain" });
        dispatchPaste(textEl, { files: [file] });
        await waitFor(() => {
            expect(textEl.value).toBe("paste-data");
        });
        expect(app.notify.show).toHaveBeenCalledWith("Вставлен файл: clip.txt", "success");
    });

    it("dragenter → оверлей активен, dragleave → скрыт", () => {
        const overlay = getOverlay();
        expect(overlay).toBeTruthy();

        document.dispatchEvent(new Event("dragenter", { bubbles: true, cancelable: true }));
        expect(overlay.classList.contains("is-active")).toBe(true);

        document.dispatchEvent(new Event("dragleave", { bubbles: true, cancelable: true }));
        expect(overlay.classList.contains("is-active")).toBe(false);
    });
});
