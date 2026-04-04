// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { NotificationCenter } from "../../static/js/modules/notifications.js";

describe("NotificationCenter.show", () => {
    let container;
    let nc;

    beforeEach(() => {
        document.body.innerHTML = `<div id="toastRoot"></div>`;
        container = document.getElementById("toastRoot");
        nc = new NotificationCenter({
            toastContainer: container,
            statusHideMs: 100,
            toastHideMs: 100,
            maxToasts: 4,
        });
    });

    afterEach(() => {
        vi.useRealTimers();
        vi.restoreAllMocks();
        document.body.innerHTML = "";
    });

    it("show('Текст', 'error') → элемент .toast.error в DOM", () => {
        nc.show("Текст", "error");
        const toast = container.querySelector(".toast.error");
        expect(toast).toBeTruthy();
        expect(toast.getAttribute("role")).toBe("alert");
    });

    it("show('Текст', 'success') → .toast.success", () => {
        nc.show("Текст", "success");
        const toast = container.querySelector(".toast.success");
        expect(toast).toBeTruthy();
        expect(toast.getAttribute("role")).toBe("status");
    });

    it("текст toast совпадает с переданным", () => {
        nc.show("Сообщение для проверки", "info");
        const content = container.querySelector(".toast.info .toast-content");
        expect(content.textContent).toBe("Сообщение для проверки");
    });

    it("после таймаута (fakeTimers) toast удалён из DOM", () => {
        vi.useFakeTimers();
        nc.show("Уйдёт", "error");
        expect(container.querySelector(".toast")).toBeTruthy();

        vi.advanceTimersByTime(100);
        vi.advanceTimersByTime(220);

        expect(container.querySelector(".toast")).toBeNull();
    });

    it("два show() подряд → два toast одновременно", () => {
        nc.show("Первый", "info");
        nc.show("Второй", "info");
        const toasts = container.querySelectorAll(".toast");
        expect(toasts.length).toBe(2);
        expect([...toasts].map((t) => t.querySelector(".toast-content")?.textContent)).toEqual([
            "Первый",
            "Второй",
        ]);
    });

    it("show с action-кнопкой → кнопка кликабельна, вызывает onAction", () => {
        const onAction = vi.fn();
        nc.show("С действием", "warning", {
            actionLabel: "Сделать",
            onAction,
        });
        const btn = container.querySelector("button.toast-action-btn");
        expect(btn).toBeTruthy();
        expect(btn.textContent).toBe("Сделать");
        btn.click();
        expect(onAction).toHaveBeenCalledTimes(1);
    });
});
