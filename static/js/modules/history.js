function escapeHtml(value) {
    return (value || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/\"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

/** @param {string} key file name */
export const HISTORY_TEXT_KEY = (key) => `magnolia_history_text:${key}`;
/** @param {string} key file name */
export const HISTORY_VOICE_KEY = (key) => `magnolia_history_voice:${key}`;

function formatDate(value) {
    if (!value) return "-";
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString("ru-RU");
}

function formatSize(bytes) {
    if (!bytes) return "-";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function formatSizeMaybe(bytes) {
    const n = Number(bytes);
    if (!Number.isFinite(n) || n <= 0) return null;
    return formatSize(n);
}

function isSizeZeroish(display) {
    const s = String(display || "").trim();
    if (!s || s === "-") return true;
    if (/^0\.0+\s*(MB|KB|B)/i.test(s)) return true;
    return false;
}

function formatDiskSizeDisplay(size) {
    if (typeof size === "string") {
        if (!size.trim() || isSizeZeroish(size)) return null;
        return size;
    }
    if (typeof size === "number") return formatSizeMaybe(size);
    return null;
}

function truncateText(value, max = 40) {
    const text = String(value || "");
    if (text.length <= max) return text;
    return `${text.slice(0, max - 1)}…`;
}

/** Парсинг даты для сортировки (файлы с диска — строка time) */
function parseSortDate(item) {
    if (item._sortMs != null) return item._sortMs;
    const raw = item.created_at || item.created || item.time || null;
    if (!raw) return 0;
    const t = new Date(raw).getTime();
    return Number.isFinite(t) ? t : 0;
}

function formatShortRuDate(ms) {
    if (!ms) return "—";
    const d = new Date(ms);
    return d.toLocaleDateString("ru-RU", { day: "numeric", month: "short" });
}

function formatLongRuDate(ms) {
    if (!ms) return "";
    const d = new Date(ms);
    return d.toLocaleDateString("ru-RU", { day: "numeric", month: "long" });
}

function formatDurationMmSs(ms) {
    if (ms == null || !Number.isFinite(Number(ms)) || Number(ms) <= 0) return "";
    const s = Math.round(Number(ms) / 1000);
    const m = Math.floor(s / 60);
    const sec = s % 60;
    return `${m}:${String(sec).padStart(2, "0")}`;
}

/** Время суток для различия записей без превью (одна дата) */
function formatTimeHm(ms) {
    if (!ms) return "";
    const d = new Date(ms);
    return d.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
}

function isPlaceholderVoice(v) {
    const s = String(v || "").trim();
    return !s || s === "—" || s === "-";
}

/** Имя файла осмысленное (не дефолтное «audio» без контекста) */
function isMeaningfulFileName(name) {
    const n = String(name || "").trim();
    if (!n) return false;
    const lower = n.toLowerCase();
    if (lower === "audio" || lower === "audio.mp3") return false;
    return true;
}

function buildPrimaryLine(item) {
    const preview =
        (item.textPreview && String(item.textPreview).trim())
        || (item._textFromStorage && String(item._textFromStorage).trim())
        || "";
    const voiceRaw = (item.voiceLabel || item._voiceFromStorage || "").trim();
    const voice = isPlaceholderVoice(voiceRaw) ? "" : voiceRaw;
    const dateShort = formatShortRuDate(item._sortMs);
    const timeHm = formatTimeHm(item._sortMs);
    const dur = formatDurationMmSs(item.durationMs);

    if (preview) {
        const parts = [truncateText(preview, 40), voice, dateShort].filter(Boolean);
        let line = parts.join(" · ");
        if (dur) line = `${line} · ${dur}`;
        return line;
    }

    const name = String(item.displayName || item.name || "").trim();
    if (name && isMeaningfulFileName(name)) {
        const parts = [truncateText(name, 48), dateShort].filter(Boolean);
        let line = parts.join(" · ");
        if (dur) line = `${line} · ${dur}`;
        return line;
    }

    const head =
        item._sortMs
            ? `Синтез · ${formatLongRuDate(item._sortMs)} · ${timeHm}`
            : "Синтез";
    const tail = [voice, dur].filter(Boolean);
    return tail.length ? `${head} · ${tail.join(" · ")}` : head;
}

/**
 * Sprint 2.1 — объединение /files и /api/history в один список с дедупом по имени.
 */
function buildUnifiedItems(diskFiles, sessionFiles) {
    const disk = Array.isArray(diskFiles) ? diskFiles : [];
    const session = Array.isArray(sessionFiles) ? sessionFiles : [];

    const rows = [];

    for (const file of disk) {
        const storageName = file.name || "audio";
        const displayName = file.display_name || storageName;
        const url = `/audio/${encodeURIComponent(storageName || "")}`;
        rows.push({
            key: (storageName || "").toLowerCase(),
            name: storageName,
            displayName,
            displaySize: formatDiskSizeDisplay(file.size),
            displayDate: formatDate(file.time),
            _sortMs: parseSortDate({ time: file.time }),
            source: "disk",
            sourceLabel: "Сервер",
            textPreview: "",
            voiceLabel: "",
            durationMs: null,
            playUrl: url,
            downloadUrl: url,
        });
    }

    for (const file of session) {
        const storageName = file.file_name || file.filename || "audio";
        const displayName = file.display_name || storageName;
        const fileUrl = file.file_url || `/audio/${encodeURIComponent(storageName)}`;
        const sizeRaw = file.file_size ?? file.size;
        rows.push({
            key: (storageName || "").toLowerCase(),
            name: storageName,
            displayName,
            displaySize: formatSizeMaybe(sizeRaw),
            displayDate: formatDate(file.created_at || file.created),
            _sortMs: parseSortDate({ created_at: file.created_at || file.created }),
            source: "session",
            sourceLabel: "Локально",
            textPreview: (file.text_preview || file.textPreview || "").trim(),
            voiceLabel: (file.voice || "").trim(),
            durationMs: file.duration_ms ?? file.durationMs ?? null,
            playUrl: fileUrl,
            downloadUrl: fileUrl,
        });
    }

    rows.sort((a, b) => (b._sortMs || 0) - (a._sortMs || 0));

    const seen = new Set();
    const merged = [];
    for (const row of rows) {
        if (!row.key) {
            merged.push(row);
            continue;
        }
        if (seen.has(row.key)) continue;
        seen.add(row.key);
        merged.push(row);
    }

    return merged;
}

function enrichFromStorage(items) {
    for (const it of items) {
        try {
            const t = localStorage.getItem(HISTORY_TEXT_KEY(it.name));
            if (t) it._textFromStorage = t;
            const v = localStorage.getItem(HISTORY_VOICE_KEY(it.name));
            if (v) it._voiceFromStorage = v;
        } catch {
            /* ignore */
        }
    }
}

export class HistoryModule {
    constructor(options = {}) {
        this.api = options.api;
        this.elements = options.elements;
        this.notify = options.notify;
        this.onPlayFile = options.onPlayFile;
        /** @type {ReturnType<typeof buildUnifiedItems>} */
        this._items = [];
        this._pendingRemove = new Map();
    }

    bind() {
        this.elements.unifiedHistoryList?.addEventListener("click", (event) => {
            const playBtn = event.target.closest("[data-play-url]");
            if (playBtn) {
                const url = playBtn.dataset.playUrl;
                const name = playBtn.dataset.playName || "audio";
                if (url) this.onPlayFile?.(url, name);
                return;
            }

            const removeBtn = event.target.closest("[data-remove-key]");
            if (removeBtn) {
                const key = removeBtn.getAttribute("data-remove-key");
                if (key) this.removeWithUndo(key);
            }
        });
    }

    async loadAll() {
        await Promise.all([this.loadUnified(), this.loadStats()]);
    }

    async loadUnified() {
        const container = this.elements.unifiedHistoryList;
        if (!container) return;

        try {
            const [diskRaw, historyPayload] = await Promise.all([
                this.api.getFiles().catch(() => []),
                this.api.getHistory().catch(() => ({})),
            ]);
            const diskFiles = Array.isArray(diskRaw) ? diskRaw : [];
            const sessionFiles = historyPayload?.files || [];
            this._items = buildUnifiedItems(diskFiles, sessionFiles);
            enrichFromStorage(this._items);
            this.renderUnifiedList();
        } catch (error) {
            container.innerHTML = '<div class="empty-state">Не удалось загрузить список</div>';
            this.notify?.show(`Ошибка списка: ${error.message}`, "error");
        }
    }

    renderUnifiedList() {
        const container = this.elements.unifiedHistoryList;
        if (!container) return;
        const countEl = document.getElementById("historyCount");

        const list = this._items;

        if (!list.length) {
            if (countEl) countEl.textContent = "0";
            container.innerHTML = "";
            return;
        }
        if (countEl) countEl.textContent = String(list.length);

        container.innerHTML = list
            .map((item) => {
                const primary = escapeHtml(buildPrimaryLine(item));
                const playUrl = escapeHtml(item.playUrl);
                const playName = escapeHtml(item.displayName || item.name);
                const dl = escapeHtml(item.downloadUrl);
                const removeKey = escapeHtml(item.key);
                const downloadName = escapeHtml(item.displayName || item.name);
                const sizeHtml =
                    item.displaySize
                        ? `<span class="unified-history-size">${escapeHtml(item.displaySize)}</span>`
                        : "";

                const removingClass = this._pendingRemove.has(item.key) ? " removing" : "";
                return `
                <div class="unified-history-row${removingClass}${sizeHtml ? "" : " unified-history-row--no-size"}" data-history-row data-id="${escapeHtml(item.key)}">
                    <div class="unified-history-line">
                        <div class="unified-history-main" title="${escapeHtml(item.name)}">${primary}</div>
                        ${sizeHtml}
                        <div class="unified-history-actions">
                            <button type="button" class="history-action" data-play-url="${playUrl}" data-play-name="${playName}" aria-label="Воспроизвести">▶</button>
                            <a class="history-action" href="${dl}" download="${downloadName}" aria-label="Скачать">⬇</a>
                            <button type="button" class="history-action history-remove-btn" data-remove-key="${removeKey}" aria-label="Удалить из истории">×</button>
                        </div>
                    </div>
                </div>
            `;
            })
            .join("");
    }

    /**
     * Отложенное удаление: строка помечается `.removing`, через 5 с — снимается с сервера и из списка.
     * До истечения таймера можно вызвать `undoRemove(key)` или «Отменить» в тосте.
     */
    removeWithUndo(key) {
        if (!key) return;
        const idx = this._items.findIndex((i) => i.key === key);
        if (idx < 0) return;
        if (this._pendingRemove.has(key)) return;

        const entry = {
            item: this._items[idx],
            index: idx,
            timer: null,
        };
        entry.timer = setTimeout(() => {
            this._finalizeRemove(key);
        }, 5000);
        this._pendingRemove.set(key, entry);
        this.renderUnifiedList();

        this.notify?.show("Удалено.", "warning", {
            actionLabel: "Отменить",
            onAction: () => this.undoRemove(key),
        });
    }

    undoRemove(key) {
        const saved = this._pendingRemove.get(key);
        if (!saved) return;
        clearTimeout(saved.timer);
        this._pendingRemove.delete(key);
        this.renderUnifiedList();
    }

    _finalizeRemove(key) {
        const saved = this._pendingRemove.get(key);
        if (!saved) return;
        this._pendingRemove.delete(key);
        const idx = this._items.findIndex((i) => i.key === key);
        if (idx < 0) return;
        const [removed] = this._items.splice(idx, 1);
        this.renderUnifiedList();
        try {
            this.api?.delete?.(removed.name);
        } catch {
            /* ignore */
        }
    }

    async loadStats() {
        if (!this.elements.userStats) return;

        try {
            const data = await this.api.getStats();
            const stats = data?.stats || {};
            this.elements.userStats.innerHTML = `
                <div class="stats-grid">
                    <div class="stat-card"><div class="stat-value">${stats.total_syntheses || 0}</div><div class="stat-label">Синтезов</div></div>
                    <div class="stat-card"><div class="stat-value">${stats.successful || 0}</div><div class="stat-label">Успешно</div></div>
                    <div class="stat-card"><div class="stat-value">${stats.failed || 0}</div><div class="stat-label">Ошибок</div></div>
                    <div class="stat-card"><div class="stat-value">${stats.avg_time_ms || "-"}</div><div class="stat-label">Ср. время (мс)</div></div>
                </div>
            `;
        } catch (error) {
            this.elements.userStats.innerHTML = '<div class="empty-state">Не удалось загрузить статистику</div>';
            this.notify?.show(`Ошибка статистики: ${error.message}`, "warning");
        }
    }

    async cleanupFiles(days = 7, confirmed = false) {
        if (!confirmed) {
            this.notify?.show("Требуется подтверждение удаления", "warning");
            return;
        }

        try {
            const result = await this.api.cleanupFiles(days);
            this.notify?.show(result?.message || "Файлы очищены", "success");
            await this.loadUnified();
        } catch (error) {
            this.notify?.show(`Ошибка при очистке: ${error.message}`, "error");
        }
    }

    async deleteAllFiles(confirmed = false) {
        if (!confirmed) {
            this.notify?.show("Требуется подтверждение удаления", "warning");
            return;
        }

        try {
            const result = await this.api.deleteAllFiles();
            this.notify?.show(result?.message || "Файлы удалены", "success");
            await this.loadUnified();
        } catch (error) {
            this.notify?.show(`Ошибка при удалении: ${error.message}`, "error");
        }
    }
}

export default HistoryModule;
