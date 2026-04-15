// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { HistoryModule } from "../../static/js/modules/history.js";

let PremiumApp;

describe("Global processing lock", () => {
    beforeEach(async () => {
        document.body.innerHTML = `
            <button id="synthesisBtn">Синтезировать</button>
            <button class="cleanup-btn" data-action="cleanup">Очистить</button>
            <button data-remove-key="k1">Удалить</button>
            <button id="cancelBtn" hidden>Отмена</button>
            <span id="historyCount">1</span>
            <div id="unifiedHistoryList"></div>
        `;
        globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__ = true;
        ({ PremiumApp } = await import("../../static/js/app.js"));
    });

    afterEach(() => {
        vi.restoreAllMocks();
        delete globalThis.__DISABLE_PREMIUM_APP_AUTOBOOT__;
        document.body.innerHTML = "";
    });

    it("A: при isProcessing=true блокирует ключевые кнопки", () => {
        PremiumApp.prototype.applyGlobalProcessingLock.call({}, true);

        expect(document.getElementById("synthesisBtn")?.disabled).toBe(true);
        expect(document.querySelector(".cleanup-btn")?.disabled).toBe(true);
        expect(document.querySelector("[data-remove-key]")?.disabled).toBe(true);
    });

    it("B: удаление из истории при process не вызывает API", () => {
        vi.useFakeTimers();
        const api = { delete: vi.fn(), getFiles: vi.fn(), getHistory: vi.fn(), getStats: vi.fn() };
        const history = new HistoryModule({
            api,
            notify: { show: vi.fn() },
            stateManager: { get: () => true },
            elements: { unifiedHistoryList: document.getElementById("unifiedHistoryList") },
        });
        history._items = [
            {
                key: "k1",
                name: "k1.mp3",
                displayName: "k1.mp3",
                displaySize: "1 KB",
                displayDate: "now",
                _sortMs: Date.now(),
                status: "ready",
                playUrl: "/audio/k1.mp3",
                downloadUrl: "/audio/k1.mp3",
            },
        ];

        history.removeWithUndo("k1");
        vi.advanceTimersByTime(6000);

        expect(api.delete).not.toHaveBeenCalled();
        vi.useRealTimers();
    });

    it("C: при isProcessing=false кнопки снова активны", () => {
        PremiumApp.prototype.applyGlobalProcessingLock.call({}, true);
        PremiumApp.prototype.applyGlobalProcessingLock.call({}, false);

        expect(document.getElementById("synthesisBtn")?.disabled).toBe(false);
        expect(document.querySelector(".cleanup-btn")?.disabled).toBe(false);
        expect(document.querySelector("[data-remove-key]")?.disabled).toBe(false);
    });
});
