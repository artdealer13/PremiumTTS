import AudioPlayer from "./audioPlayer.js";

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

function normalizeHistoryStatus(raw) {
    const status = String(raw || "").toLowerCase();
    if (status === "missing" || status === "corrupt") return status;
    return "ready";
}

function statusUi(status) {
    if (status === "missing") {
        return { label: "Нет файла", cls: "history-status--missing", icon: "●" };
    }
    if (status === "corrupt") {
        return { label: "Поврежден", cls: "history-status--corrupt", icon: "●" };
    }
    return { label: "Готов", cls: "history-status--ready", icon: "●" };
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
            textPreview: "",
            voiceLabel: "",
            durationMs: null,
            status: "ready",
            playUrl: url,
            downloadUrl: url,
        });
    }

    for (const file of session) {
        const storageName = file.file_name || file.filename || "audio";
        const displayName = file.display_name || storageName;
        const fileUrl = file.file_url || `/audio/${encodeURIComponent(storageName)}`;
        const status = normalizeHistoryStatus(file.status);
        const sizeRaw = file.file_size ?? file.size;
        if (status === "ready" && Number.isFinite(Number(sizeRaw)) && Number(sizeRaw) <= 0) {
            continue;
        }
        rows.push({
            key: (storageName || "").toLowerCase(),
            name: storageName,
            displayName,
            displaySize: formatSizeMaybe(sizeRaw),
            displayDate: formatDate(file.created_at || file.created),
            _sortMs: parseSortDate({ created_at: file.created_at || file.created }),
            source: "session",
            textPreview: (file.text_preview || file.textPreview || "").trim(),
            voiceLabel: (file.voice || "").trim(),
            durationMs: file.duration_ms ?? file.durationMs ?? null,
            status,
            playUrl: status === "ready" ? fileUrl : null,
            downloadUrl: status === "ready" ? fileUrl : null,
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
        this.stateManager = options.stateManager;
        this.onPlayFile = options.onPlayFile;
        this.onRetrySynthesis = options.onRetrySynthesis;
        /** @type {ReturnType<typeof buildUnifiedItems>} */
        this._items = [];
        this._pendingRemove = new Map();
        this._players = new Map();
        this._activeKey = null;

        if (typeof this.stateManager?.subscribe === "function") {
            this.stateManager.subscribe("files", (data) => this._onFilesStateChange(data?.newValue));
        }
    }

    _onFilesStateChange(nextItems) {
        this._items = Array.isArray(nextItems) ? nextItems : [];
        this.renderUnifiedList();
    }

    _publishFilesState(nextItems = this._items) {
        if (typeof this.stateManager?.set === "function") {
            // Clone array so StateManager emits change even when items are same refs.
            this.stateManager.set("files", [...nextItems]);
            return;
        }
        this._items = Array.isArray(nextItems) ? nextItems : [];
        this.renderUnifiedList();
    }

    _isProcessing() {
        return Boolean(this.stateManager?.get?.("isProcessing"));
    }

    bind() {
        this.elements.unifiedHistoryList?.addEventListener("click", (event) => {
            const retryLoadBtn = event.target.closest("[data-history-retry]");
            if (retryLoadBtn) {
                this.loadAll();
                return;
            }

            const removeBtn = event.target.closest("[data-remove-key]");
            if (removeBtn) {
                const key = removeBtn.getAttribute("data-remove-key");
                if (key) this.removeWithUndo(key);
                return;
            }

            const retryBtn = event.target.closest("[data-retry-key]");
            if (retryBtn) {
                const key = retryBtn.getAttribute("data-retry-key");
                if (key) this.retryFromHistory(key);
            }
        });
    }

    async loadAll() {
        await Promise.all([this.loadUnified(), this.loadStats()]);
    }

    async loadUnified() {
        const container = this.elements.unifiedHistoryList;
        if (!container) return;

        container.innerHTML = `
            <article class="history-synth-card rounded-2xl border border-white/10 bg-slate-900/60 p-4 animate-pulse">
                <div class="h-10 rounded-lg bg-white/10"></div>
                <div class="mt-3 h-4 w-3/4 rounded bg-white/10"></div>
                <div class="mt-2 h-3 w-1/2 rounded bg-white/10"></div>
            </article>
            <article class="history-synth-card rounded-2xl border border-white/10 bg-slate-900/60 p-4 animate-pulse hidden sm:block">
                <div class="h-10 rounded-lg bg-white/10"></div>
                <div class="mt-3 h-4 w-2/3 rounded bg-white/10"></div>
                <div class="mt-2 h-3 w-1/3 rounded bg-white/10"></div>
            </article>
        `;

        try {
            const [diskRaw, historyPayload] = await Promise.all([
                this.api.getFiles().catch(() => []),
                this.api.getHistory().catch(() => ({})),
            ]);
            const diskFiles = Array.isArray(diskRaw) ? diskRaw : [];
            const sessionFiles = historyPayload?.files || [];
            const mergedItems = buildUnifiedItems(diskFiles, sessionFiles);
            enrichFromStorage(mergedItems);
            if (typeof this.stateManager?.set === "function") {
                this.stateManager.set("files", mergedItems);
            } else {
                this._items = mergedItems;
                this.renderUnifiedList();
            }
        } catch (error) {
            container.innerHTML = `
                <article class="history-synth-card rounded-2xl border border-rose-400/35 bg-rose-500/10 p-4 text-sm text-rose-100">
                    <p class="m-0">Не удалось загрузить список</p>
                    <button type="button" data-history-retry class="mt-3 inline-flex items-center rounded-lg border border-rose-300/40 bg-rose-500/20 px-3 py-1.5 text-xs font-semibold text-rose-50 transition-colors duration-200 hover:bg-rose-500/35 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-300/50">Retry</button>
                </article>
            `;
            this.notify?.show(`Ошибка списка: ${error.message}`, "error");
        }
    }

    renderUnifiedList() {
        const container = this.elements.unifiedHistoryList;
        if (!container) return;
        const countEl = document.getElementById("historyCount");
        const template = document.getElementById("historyCardTemplate");

        const list = this._items;
        this.teardownPlayers();

        if (!list.length) {
            if (countEl) countEl.textContent = "0";
            container.innerHTML = '<article class="history-synth-card history-synth-card--empty rounded-2xl border border-dashed border-white/15 bg-slate-900/60 p-4 text-sm text-slate-400"><p>История пока пуста. Первый синтез появится здесь.</p></article>';
            return;
        }
        if (countEl) countEl.textContent = String(list.length);

        const fragment = document.createDocumentFragment();
        for (const item of list) {
            const itemStatus = normalizeHistoryStatus(item.status);
            let node = template instanceof HTMLTemplateElement
                ? template.content.firstElementChild?.cloneNode(true)
                : null;

            if (!(node instanceof HTMLElement)) {
                const fallback = document.createElement("article");
                fallback.className = "history-synth-card group relative overflow-hidden rounded-2xl border border-white/10 bg-slate-900/75 p-4 shadow-[0_12px_35px_rgba(2,6,23,0.36)] transition-all duration-300 hover:-translate-y-0.5 hover:border-brand-500/35 hover:shadow-[0_18px_42px_rgba(23,70,162,0.28)]";
                fallback.innerHTML = `
                    <div class="history-synth-card__player mb-3 rounded-xl border border-white/10 bg-slate-950/70 p-2" data-card-player></div>
                    <div class="history-synth-card__content min-w-0">
                        <p class="history-synth-card__preview truncate text-sm font-medium text-slate-100" data-card-preview></p>
                        <div class="history-synth-card__meta mt-2 flex flex-wrap gap-2 text-xs text-slate-400">
                            <span class="rounded-md bg-white/5 px-2 py-1" data-card-date></span>
                            <span class="rounded-md bg-white/5 px-2 py-1" data-card-voice></span>
                            <span class="rounded-md bg-white/5 px-2 py-1" data-card-size></span>
                            <span data-card-status class="history-status-pill inline-flex items-center rounded-full border border-brand-500/30 bg-brand-500/15 px-2 py-1 text-[11px] font-semibold text-brand-50"></span>
                        </div>
                    </div>
                    <div class="history-synth-card__actions mt-3 flex flex-wrap gap-2">
                        <a class="history-card-btn inline-flex items-center rounded-lg border border-white/15 bg-white/5 px-2.5 py-1.5 text-xs font-medium text-slate-200 transition-colors duration-200 hover:bg-white/10" data-card-download href="#" download>Скачать</a>
                        <button type="button" class="history-card-btn history-card-btn--retry inline-flex items-center rounded-lg border border-emerald-400/35 bg-emerald-500/15 px-2.5 py-1.5 text-xs font-medium text-emerald-100 transition-colors duration-200 hover:bg-emerald-500/25" data-retry-key="" hidden>Повторить</button>
                        <button type="button" class="history-card-btn history-card-btn--delete inline-flex items-center rounded-lg border border-rose-400/35 bg-rose-500/15 px-2.5 py-1.5 text-xs font-medium text-rose-100 transition-colors duration-200 hover:bg-rose-500/25" data-remove-key="">Удалить</button>
                    </div>
                `;
                node = fallback;
            }

            node.dataset.historyCardId = item.key;
            node.dataset.id = item.key;
            if (this._pendingRemove.has(item.key)) node.classList.add("removing");
            node.classList.remove(
                "history-synth-card--status-ready",
                "history-synth-card--status-missing",
                "history-synth-card--status-corrupt",
            );
            node.classList.add(`history-synth-card--status-${itemStatus}`);

            const previewEl = node.querySelector("[data-card-preview]");
            const dateEl = node.querySelector("[data-card-date]");
            const voiceEl = node.querySelector("[data-card-voice]");
            const sizeEl = node.querySelector("[data-card-size]");
            const statusEl = node.querySelector("[data-card-status]");
            const playerEl = node.querySelector("[data-card-player]");
            const downloadEl = node.querySelector("[data-card-download]");
            const removeEl = node.querySelector("[data-remove-key]");
            const retryEl = node.querySelector("[data-retry-key]");

            if (previewEl) {
                previewEl.textContent = buildPrimaryLine(item);
                previewEl.setAttribute("title", item.displayName || item.name || "");
            }
            if (dateEl) dateEl.textContent = item.displayDate || "—";
            if (voiceEl) voiceEl.textContent = item.voiceLabel || item._voiceFromStorage || "Голос: —";
            if (sizeEl) sizeEl.textContent = item.displaySize || "—";
            if (statusEl instanceof HTMLElement) {
                const ui = statusUi(itemStatus);
                statusEl.textContent = `${ui.icon} ${ui.label}`;
                statusEl.classList.remove("history-status--ready", "history-status--missing", "history-status--corrupt");
                statusEl.classList.add("history-status-pill", ui.cls);
            }

            if (playerEl instanceof HTMLElement) {
                if (itemStatus === "ready" && item.playUrl) {
                    const player = new AudioPlayer({
                        root: playerEl,
                        src: item.playUrl,
                        playbackRates: [0.8, 1.0, 1.2],
                        onPlay: () => {
                            this.pauseAllPlayersExcept(item.key);
                            this._activeKey = item.key;
                            node.classList.add("history-synth-card--playing");
                        },
                        onPause: () => {
                            if (this._activeKey === item.key) this._activeKey = null;
                            node.classList.remove("history-synth-card--playing");
                        },
                        onEnded: () => {
                            if (this._activeKey === item.key) this._activeKey = null;
                            node.classList.remove("history-synth-card--playing");
                        },
                        onError: () => {
                            node.classList.remove("history-synth-card--playing");
                            this.notify?.show("Не удалось воспроизвести файл", "warning");
                        },
                    });
                    const playerButton = playerEl.querySelector("[data-audio-play]");
                    if (playerButton instanceof HTMLButtonElement) {
                        playerButton.classList.add("history-action");
                        playerButton.setAttribute("data-play-url", item.playUrl);
                    }
                    this._players.set(item.key, player);
                } else {
                    playerEl.innerHTML = '<div class="history-player-unavailable">Воспроизведение недоступно</div>';
                }
            }

            if (downloadEl instanceof HTMLAnchorElement) {
                downloadEl.classList.add("history-action");
                if (item.downloadUrl) {
                    downloadEl.href = item.downloadUrl;
                    downloadEl.removeAttribute("aria-disabled");
                    downloadEl.classList.remove("is-disabled");
                    downloadEl.tabIndex = 0;
                } else {
                    downloadEl.href = "#";
                    downloadEl.setAttribute("aria-disabled", "true");
                    downloadEl.classList.add("is-disabled");
                    downloadEl.tabIndex = -1;
                }
                downloadEl.download = item.displayName || item.name || "audio";
            }

            if (removeEl) {
                removeEl.setAttribute("data-remove-key", item.key);
                if (removeEl instanceof HTMLButtonElement) {
                    const disabled = this._isProcessing();
                    removeEl.disabled = disabled;
                    removeEl.setAttribute("aria-disabled", disabled ? "true" : "false");
                }
            }

            if (retryEl instanceof HTMLButtonElement) {
                retryEl.setAttribute("data-retry-key", item.key);
                retryEl.hidden = itemStatus === "ready";
                retryEl.disabled = itemStatus === "ready" || this._isProcessing();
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

    pauseAllPlayersExcept(exceptKey = null) {
        for (const [key, player] of this._players.entries()) {
            if (exceptKey && key === exceptKey) continue;
            try {
                player.pause();
            } catch {
                /* ignore */
            }
            this.getCardNodeByKey(key)?.classList.remove("history-synth-card--playing");
        }
        if (!exceptKey) this._activeKey = null;
    }

    teardownPlayers() {
        for (const player of this._players.values()) {
            try {
                player.destroy();
            } catch {
                /* ignore destroy errors */
            }
        }
        this._players.clear();
        this._activeKey = null;
    }

    /**
     * Отложенное удаление: строка помечается `.removing`, через 5 с — снимается с сервера и из списка.
     * До истечения таймера можно вызвать `undoRemove(key)` или «Отменить» в тосте.
     */
    removeWithUndo(key) {
        if (this._isProcessing()) {
            this.notify?.show("Во время синтеза удаление недоступно", "warning");
            return;
        }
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
        const nextFiles = [...this._items];
        this._publishFilesState(nextFiles);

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
        const nextFiles = [...this._items];
        this._publishFilesState(nextFiles);
    }

    async _finalizeRemove(key) {
        const saved = this._pendingRemove.get(key);
        if (!saved) return;
        const player = this._players.get(key);
        if (player) {
            try {
                player.destroy();
            } catch {
                /* ignore */
            }
            this._players.delete(key);
        }
        this._pendingRemove.delete(key);
        const removed = this._items.find((item) => item.key === key);
        if (!removed) return;
        const nextFiles = this._items.filter((item) => item.key !== key);
        this._publishFilesState(nextFiles);
        try {
            if (typeof this.api?.del === "function") {
                await this.api.del(`/files/${encodeURIComponent(removed.name)}`, {
                    retry: 0,
                    silent: true,
                });
            }
        } catch {
            // File may already be removed in another session; keep UI state.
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

    async retryFromHistory(key) {
        if (this._isProcessing()) {
            this.notify?.show("Дождитесь завершения синтеза", "warning");
            return;
        }
        const item = this.getItemByKey(key);
        if (!item) return;
        if (typeof this.onRetrySynthesis !== "function") {
            this.notify?.show("Повтор синтеза недоступен в текущем режиме", "warning");
            return;
        }
        try {
            await this.onRetrySynthesis(item);
        } catch (error) {
            const message = error instanceof Error ? error.message : "Повтор синтеза завершился ошибкой";
            this.notify?.show(message, "error");
        }
    }

    async cleanupFiles(days = 7, confirmed = false) {
        if (this._isProcessing()) {
            this.notify?.show("Во время синтеза очистка недоступна", "warning");
            return;
        }
        if (!confirmed) {
            this.notify?.show("Требуется подтверждение удаления", "warning");
            return;
        }

        try {
            const result = await this.api.cleanupFiles(days);
            this.notify?.show(result?.message || "Файлы очищены", "success");
            if (typeof this.stateManager?.set === "function") {
                this.stateManager.set("files", []);
            } else {
                this._items = [];
                this.renderUnifiedList();
            }
        } catch (error) {
            this.notify?.show(`Ошибка при очистке: ${error.message}`, "error");
        }
    }

    async deleteAllFiles(confirmed = false) {
        if (this._isProcessing()) {
            this.notify?.show("Во время синтеза удаление недоступно", "warning");
            return;
        }
        if (!confirmed) {
            this.notify?.show("Требуется подтверждение удаления", "warning");
            return;
        }

        try {
            const result = await this.api.deleteAllFiles();
            this.notify?.show(result?.message || "Файлы удалены", "success");
            if (typeof this.stateManager?.set === "function") {
                this.stateManager.set("files", []);
            } else {
                this._items = [];
                this.renderUnifiedList();
            }
        } catch (error) {
            this.notify?.show(`Ошибка при удалении: ${error.message}`, "error");
        }
    }
}

export default HistoryModule;
