// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { createSynthesisErrorHandler } from "../../static/js/modules/synthesisErrorRecovery.js";

describe("createSynthesisErrorHandler", () => {
    let app;
    let notify;

    beforeEach(() => {
        notify = { show: vi.fn() };
        app = { notify };
        document.body.innerHTML = `<form id="ttsForm"></form>`;
        document.getElementById("ttsForm").requestSubmit = vi.fn();
    });

    afterEach(() => {
        document.body.innerHTML = "";
        vi.restoreAllMocks();
    });

    function callOnAction(index = 0) {
        const third = notify.show.mock.calls[index][2];
        third?.onAction?.();
    }

    it("isAbort → предупреждение и onAction вызывает requestSubmit формы", () => {
        const handler = createSynthesisErrorHandler(app);
        handler(new Error("x"), { isAbort: true });

        expect(notify.show).toHaveBeenCalledWith(
            "Синтез отменён. Текст сохранён — можно запустить снова.",
            "warning",
            expect.objectContaining({ actionLabel: "Запустить снова" }),
        );
        callOnAction();
        expect(document.getElementById("ttsForm").requestSubmit).toHaveBeenCalled();
    });

    it("AbortError по имени обрабатывается как отмена", () => {
        const handler = createSynthesisErrorHandler(app);
        const err = new Error("aborted");
        err.name = "AbortError";
        handler(err, {});

        expect(notify.show).toHaveBeenCalledWith(
            expect.stringContaining("Синтез отменён"),
            "warning",
            expect.anything(),
        );
    });

    it("Failed to fetch → сеть и повтор", () => {
        const handler = createSynthesisErrorHandler(app);
        handler(new Error("Failed to fetch"), {});

        expect(notify.show).toHaveBeenCalledWith(
            "Нет подключения к серверу.",
            "error",
            expect.objectContaining({ actionLabel: "Попробовать снова" }),
        );
        callOnAction();
        expect(document.getElementById("ttsForm").requestSubmit).toHaveBeenCalled();
    });

    it("NetworkError в тексте → сеть", () => {
        const handler = createSynthesisErrorHandler(app);
        handler(new Error("NetworkError when fetching"), {});

        expect(notify.show).toHaveBeenCalledWith(
            "Нет подключения к серверу.",
            "error",
            expect.anything(),
        );
    });

    it("status 429 → только предупреждение без action", () => {
        const handler = createSynthesisErrorHandler(app);
        const err = new Error("limit");
        err.status = 429;
        handler(err, {});

        expect(notify.show).toHaveBeenCalledWith(
            "Слишком много запросов. Подождите ~15 с.",
            "warning",
        );
    });

    it("status >= 500 → сервер и повтор", () => {
        const handler = createSynthesisErrorHandler(app);
        const err = new Error("boom");
        err.status = 502;
        handler(err, {});

        expect(notify.show).toHaveBeenCalledWith(
            "Ошибка на сервере. Повторите через минуту.",
            "error",
            expect.objectContaining({ actionLabel: "Повторить" }),
        );
    });

    it("status 400 → сообщение ошибки", () => {
        const handler = createSynthesisErrorHandler(app);
        const err = new Error("bad");
        err.status = 400;
        handler(err, {});

        expect(notify.show).toHaveBeenCalledWith("bad", "error");
    });

    it("прочие ошибки → префикс и повтор", () => {
        const handler = createSynthesisErrorHandler(app);
        handler(new Error("weird"), {});

        expect(notify.show).toHaveBeenCalledWith(
            "❌ weird",
            "error",
            expect.objectContaining({ actionLabel: "Повторить" }),
        );
    });
});
