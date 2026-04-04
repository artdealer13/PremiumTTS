// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach } from "vitest";
import { HistoryModule } from "../../static/js/modules/history.js";

function mountHistoryDom() {
    document.body.innerHTML = `
        <span id="historyCount">0</span>
        <div id="unifiedHistoryList"></div>
    `;
}

function makeModule() {
    return new HistoryModule({
        api: { getFiles: vi.fn(), getHistory: vi.fn(), getStats: vi.fn() },
        notify: { show: vi.fn() },
        elements: {
            unifiedHistoryList: document.getElementById("unifiedHistoryList"),
        },
    });
}

describe("History list (F3–F6)", () => {
    beforeEach(() => {
        vi.restoreAllMocks();
        mountHistoryDom();
    });

    it("рендерит строку с превью текста и обновляет count", () => {
        const mod = makeModule();
        mod._items = [
            {
                key: "cache_123",
                name: "CACHE_1718123456_abcd1234.mp3",
                displaySize: "1.2 MB",
                displayDate: "01.01.2026, 12:00:00",
                _sortMs: Date.now(),
                sourceLabel: "Сервер",
                textPreview: "Привет, это тест синтеза речи для проверки",
                voiceLabel: "jane",
                durationMs: 5000,
                playUrl: "/audio/CACHE_1718123456_abcd1234.mp3",
                downloadUrl: "/audio/CACHE_1718123456_abcd1234.mp3",
            },
        ];

        mod.renderUnifiedList();

        expect(document.getElementById("historyCount")?.textContent).toBe("1");
        const text = document.getElementById("unifiedHistoryList")?.textContent || "";
        expect(text).toContain("Привет, это тест синтеза речи для проверки".slice(0, 20));
        expect(text).not.toMatch(/Сегодня|Вчера|Ранее на неделе/i);
    });

    it("fallback без текста: имя файла + дата", () => {
        const mod = makeModule();
        mod._items = [
            {
                key: "old",
                name: "old.mp3",
                displaySize: null,
                displayDate: "01.01.2026, 12:00:00",
                _sortMs: Date.now(),
                sourceLabel: "Сервер",
                textPreview: "",
                voiceLabel: "",
                durationMs: null,
                playUrl: "/audio/old.mp3",
                downloadUrl: "/audio/old.mp3",
            },
        ];

        mod.renderUnifiedList();

        const text = document.getElementById("unifiedHistoryList")?.textContent || "";
        expect(text).toContain("old.mp3");
    });

    it("запись «audio» без превью: дата и время без «· — ·»", () => {
        const mod = makeModule();
        const t = new Date("2026-03-21T11:32:00").getTime();
        mod._items = [
            {
                key: "a",
                name: "audio",
                displaySize: null,
                _sortMs: t,
                textPreview: "",
                voiceLabel: "",
                durationMs: null,
                playUrl: "/a",
                downloadUrl: "/a",
            },
        ];
        mod.renderUnifiedList();
        const text = document.getElementById("unifiedHistoryList")?.textContent || "";
        expect(text).toContain("Синтез");
        expect(text).not.toContain("· — ·");
        expect(text).toMatch(/\d{1,2}:\d{2}/);
    });

    it("Play/Download — класс history-action", () => {
        const mod = makeModule();
        mod._items = [
            {
                key: "a",
                name: "a.mp3",
                displaySize: "1.0 MB",
                _sortMs: Date.now(),
                textPreview: "x",
                voiceLabel: "v",
                durationMs: null,
                playUrl: "/a",
                downloadUrl: "/a",
            },
        ];
        mod.renderUnifiedList();

        expect(document.querySelector(".history-action[data-play-url]")).toBeTruthy();
        expect(document.querySelector('a.history-action[download]')).toBeTruthy();
    });
});
