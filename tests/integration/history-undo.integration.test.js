// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { HistoryModule } from "../../static/js/modules/history.js";

function mountDom() {
    document.body.innerHTML = `
        <span id="historyCount">1</span>
        <div id="unifiedHistoryList"></div>
    `;
}

function makeItem(key = "1") {
    return {
        key,
        name: `${key}.mp3`,
        displaySize: "1.0 MB",
        displayDate: "01.01.2026",
        _sortMs: Date.now(),
        sourceLabel: "Сервер",
        textPreview: "Hello",
        voiceLabel: "v",
        durationMs: null,
        playUrl: `/audio/${key}.mp3`,
        downloadUrl: `/audio/${key}.mp3`,
    };
}

describe("HistoryModule removeWithUndo / undoRemove", () => {
    let history;
    let api;

    beforeEach(() => {
        vi.useFakeTimers();
        mountDom();
        api = { del: vi.fn(), getFiles: vi.fn(), getHistory: vi.fn(), getStats: vi.fn() };
        history = new HistoryModule({
            api,
            notify: { show: vi.fn() },
            elements: {
                unifiedHistoryList: document.getElementById("unifiedHistoryList"),
            },
        });
        history._items = [makeItem("1")];
        history.renderUnifiedList();
    });

    afterEach(() => {
        vi.useRealTimers();
        vi.restoreAllMocks();
        document.body.innerHTML = "";
    });

    it("элемент получает класс .removing", () => {
        history.removeWithUndo("1");
        expect(document.querySelector('[data-id="1"]').classList.contains("removing")).toBe(true);
    });

    it("через 5 с элемент удалён из DOM", () => {
        history.removeWithUndo("1");
        vi.advanceTimersByTime(5000);
        expect(document.querySelector('[data-id="1"]')).toBeNull();
        expect(api.del).toHaveBeenCalledWith("/files/1.mp3", {
            retry: 0,
            silent: true,
        });
    });

    it("undoRemove до таймаута — элемент восстановлен (нет .removing)", () => {
        history.removeWithUndo("1");
        expect(document.querySelector('[data-id="1"]').classList.contains("removing")).toBe(true);
        history.undoRemove("1");
        expect(document.querySelector('[data-id="1"]').classList.contains("removing")).toBe(false);
    });

    it("undoRemove вызывает clearTimeout; api.del не вызывается", () => {
        const clearSpy = vi.spyOn(globalThis, "clearTimeout");
        history.removeWithUndo("1");
        history.undoRemove("1");
        expect(clearSpy).toHaveBeenCalled();
        expect(api.del).not.toHaveBeenCalled();
        vi.advanceTimersByTime(5000);
        expect(api.del).not.toHaveBeenCalled();
    });

    it("removeWithUndo с несуществующим id — не падает", () => {
        expect(() => history.removeWithUndo("nope")).not.toThrow();
    });
});
