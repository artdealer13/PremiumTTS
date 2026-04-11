function escapeHtml(value) {
    return (value || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/\"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

function cssAttrValue(value) {
    const raw = String(value || "");
    if (typeof CSS !== "undefined" && typeof CSS.escape === "function") {
        return CSS.escape(raw);
    }
    return raw.replace(/(["\\])/g, "\\$1");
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
        const sizeValue = Number.parseFloat(String(file.size || "0").replace(/[^0-9.]/g, ""));
        if (Number.isFinite(sizeValue) && sizeValue <= 0) continue;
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
        if (Number.isFinite(Number(sizeRaw)) && Number(sizeRaw) <= 0) continue;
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
        this._wavePlayers = new Map();
        this._activeWaveKey = null;
    }

    bind() {
        this.elements.unifiedHistoryList?.addEventListener("click", (event) => {
            const playBtn = event.target.closest("[data-card-play-key]");
            if (playBtn) {
                const key = playBtn.getAttribute("data-card-play-key");
                if (key) this.toggleCardPlayback(key, playBtn);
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
        const template = document.getElementById("historyCardTemplate");

        const list = this._items;
        this.teardownWaves();

        if (!list.length) {
            if (countEl) countEl.textContent = "0";
            container.innerHTML = '<article class="history-synth-card history-synth-card--empty"><p>История пока пуста. Первый синтез появится здесь.</p></article>';
            return;
        }
        if (countEl) countEl.textContent = String(list.length);

        if (!(template instanceof HTMLTemplateElement)) {
            container.innerHTML = "";
            return;
        }

        const fragment = document.createDocumentFragment();
        for (const item of list) {
            const node = template.content.firstElementChild?.cloneNode(true);
            if (!(node instanceof HTMLElement)) continue;

            node.dataset.historyCardId = item.key;
            if (this._pendingRemove.has(item.key)) node.classList.add("removing");

            const previewEl = node.querySelector("[data-card-preview]");
            const dateEl = node.querySelector("[data-card-date]");
            const voiceEl = node.querySelector("[data-card-voice]");
            const sizeEl = node.querySelector("[data-card-size]");
            const playEl = node.querySelector("[data-card-play-key]");
            const downloadEl = node.querySelector("[data-card-download]");
            const removeEl = node.querySelector("[data-remove-key]");
            const waveWrapEl = node.querySelector("[data-wave-container]");

            if (previewEl) {
                previewEl.textContent = buildPrimaryLine(item);
                previewEl.setAttribute("title", item.displayName || item.name || "");
            }
            if (dateEl) dateEl.textContent = item.displayDate || "—";
            if (voiceEl) voiceEl.textContent = item.voiceLabel || item._voiceFromStorage || "Голос: —";
            if (sizeEl) sizeEl.textContent = item.displaySize || "—";

            if (playEl) {
                playEl.setAttribute("data-card-play-key", item.key);
                playEl.setAttribute("aria-pressed", "false");
                playEl.textContent = "Play";
            }

            if (downloadEl instanceof HTMLAnchorElement) {
                downloadEl.href = item.downloadUrl;
                downloadEl.download = item.displayName || item.name || "audio";
            }

            if (removeEl) {
                removeEl.setAttribute("data-remove-key", item.key);
            }

            if (waveWrapEl instanceof HTMLElement) {
                waveWrapEl.setAttribute("data-wave-key", item.key);
            }

            fragment.appendChild(node);
        }

        container.innerHTML = "";
        container.appendChild(fragment);
    }

    getItemByKey(key) {
        return this._items.find((item) => item.key === key) || null;
    }

    getCardNodeByKey(key) {
        return this.elements.unifiedHistoryList?.querySelector(`[data-history-card-id="${cssAttrValue(key)}"]`) || null;
    }

    getWaveContainerByKey(key) {
        return this.elements.unifiedHistoryList?.querySelector(`[data-wave-key="${cssAttrValue(key)}"]`) || null;
    }

    pauseActiveWave(exceptKey = null) {
        for (const [key, wave] of this._wavePlayers.entries()) {
            if (exceptKey && key === exceptKey) continue;
            if (wave?.isPlaying?.()) wave.pause();
            this.updateCardPlayState(key, false);
        }
        if (!exceptKey) this._activeWaveKey = null;
    }

    updateCardPlayState(key, isPlaying) {
        const card = this.getCardNodeByKey(key);
        const btn = card?.querySelector("[data-card-play-key]");
        if (!(btn instanceof HTMLButtonElement)) return;
        btn.textContent = isPlaying ? "Pause" : "Play";
        btn.setAttribute("aria-pressed", isPlaying ? "true" : "false");
        card?.classList.toggle("history-synth-card--playing", Boolean(isPlaying));
    }

    async createWavePlayer(key, item) {
        const container = this.getWaveContainerByKey(key);
        if (!(container instanceof HTMLElement)) return null;
        if (!window.WaveSurfer || typeof window.WaveSurfer.create !== "function") return null;

        const wave = window.WaveSurfer.create({
            container,
            waveColor: "rgba(148, 163, 184, 0.48)",
            progressColor: "rgba(226, 232, 240, 0.95)",
            cursorColor: "rgba(248, 250, 252, 0.85)",
            barWidth: 2,
            barRadius: 2,
            barGap: 2,
            height: 34,
            normalize: true,
            responsive: true,
        });

        wave.on("play", () => {
            this.pauseActiveWave(key);
            this._activeWaveKey = key;
            this.updateCardPlayState(key, true);
        });
        wave.on("pause", () => {
            this.updateCardPlayState(key, false);
            if (this._activeWaveKey === key) this._activeWaveKey = null;
        });
        wave.on("finish", () => {
            this.updateCardPlayState(key, false);
            if (this._activeWaveKey === key) this._activeWaveKey = null;
        });
        wave.on("error", () => {
            this.updateCardPlayState(key, false);
            this.onPlayFile?.(item.playUrl, item.displayName || item.name || "audio");
        });

        wave.load(item.playUrl);
        this._wavePlayers.set(key, wave);
        return wave;
    }

    async toggleCardPlayback(key) {
        const item = this.getItemByKey(key);
        if (!item) return;

        let wave = this._wavePlayers.get(key);
        if (!wave) {
            wave = await this.createWavePlayer(key, item);
            if (!wave) {
                this.onPlayFile?.(item.playUrl, item.displayName || item.name || "audio");
                return;
            }
        }

        if (wave.isPlaying()) {
            wave.pause();
            return;
        }

        this.pauseActiveWave(key);
        try {
            await wave.play();
        } catch {
            this.onPlayFile?.(item.playUrl, item.displayName || item.name || "audio");
        }
    }

    teardownWaves() {
        for (const wave of this._wavePlayers.values()) {
            try {
                wave.destroy();
            } catch {
                /* ignore destroy errors */
            }
        }
        this._wavePlayers.clear();
        this._activeWaveKey = null;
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
        const wave = this._wavePlayers.get(key);
        if (wave) {
            try {
                wave.destroy();
            } catch {
                /* ignore */
            }
            this._wavePlayers.delete(key);
        }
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
            this.elements.userStats.innerHTML = "";

            const grid = document.createElement("div");
            grid.className = "stats-grid";

            const cards = [
                { value: stats.total_syntheses || 0, label: "Синтезов" },
                { value: stats.successful || 0, label: "Успешно" },
                { value: stats.failed || 0, label: "Ошибок" },
                { value: stats.avg_time_ms || "-", label: "Ср. время (мс)" },
            ];

            cards.forEach((card) => {
                const cardEl = document.createElement("div");
                cardEl.className = "stat-card";

                const valueEl = document.createElement("div");
                valueEl.className = "stat-value";
                valueEl.textContent = String(card.value);

                const labelEl = document.createElement("div");
                labelEl.className = "stat-label";
                labelEl.textContent = card.label;

                cardEl.appendChild(valueEl);
                cardEl.appendChild(labelEl);
                grid.appendChild(cardEl);
            });

            this.elements.userStats.appendChild(grid);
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
