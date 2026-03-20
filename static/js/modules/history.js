function escapeHtml(value) {
    return (value || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/\"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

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

export class HistoryModule {
    constructor(options = {}) {
        this.api = options.api;
        this.elements = options.elements;
        this.notify = options.notify;
        this.onPlayFile = options.onPlayFile;
    }

    bind() {
        this.elements.filesList?.addEventListener("click", (event) => {
            const playBtn = event.target.closest("[data-play-file]");
            if (playBtn) {
                this.onPlayFile?.(playBtn.dataset.playFile, playBtn.dataset.playName || playBtn.dataset.playFile);
            }
        });

        this.elements.myHistoryList?.addEventListener("click", (event) => {
            const playBtn = event.target.closest("[data-history-url]");
            if (playBtn) {
                this.onPlayFile?.(playBtn.dataset.historyUrl, playBtn.dataset.historyName || "history-file");
            }
        });
    }

    async loadAll() {
        await Promise.all([this.loadFiles(), this.loadMyHistory(), this.loadStats()]);
    }

    async loadFiles() {
        if (!this.elements.filesList) return;

        try {
            const files = await this.api.getFiles();
            if (!Array.isArray(files) || files.length === 0) {
                this.elements.filesList.innerHTML = '<div class="empty-state">No files generated yet</div>';
                return;
            }

            this.elements.filesList.innerHTML = files.map((file) => {
                const fileName = escapeHtml(file.name || "audio-file");
                return `
                    <div class="file-item">
                        <div class="file-info">
                            <h4>${fileName}</h4>
                            <div class="file-meta">${escapeHtml(file.size || "-")} • ${escapeHtml(file.time || "-")}</div>
                        </div>
                        <div class="file-actions">
                            <button class="action-btn play-btn" data-play-file="/audio/${encodeURIComponent(file.name || "")}" data-play-name="${fileName}">
                                <i class="fas fa-play"></i> Play
                            </button>
                            <a class="action-btn download-btn" href="/audio/${encodeURIComponent(file.name || "")}" download>
                                <i class="fas fa-download"></i> Download
                            </a>
                        </div>
                    </div>
                `;
            }).join("");
        } catch (error) {
            this.elements.filesList.innerHTML = '<div class="empty-state">Не удалось загрузить список файлов</div>';
            this.notify?.show(`Ошибка истории файлов: ${error.message}`, "error");
        }
    }

    async loadMyHistory() {
        if (!this.elements.myHistoryList) return;

        try {
            const data = await this.api.getHistory();
            const files = data?.files || [];

            if (!files.length) {
                this.elements.myHistoryList.innerHTML = '<div class="empty-state">История по этой сессии пуста</div>';
                return;
            }

            this.elements.myHistoryList.innerHTML = files.map((file) => {
                const name = escapeHtml(file.file_name || file.filename || "audio");
                const fileUrl = file.file_url || `/audio/${encodeURIComponent(file.file_name || file.filename || "")}`;
                return `
                    <div class="file-item">
                        <div class="file-info">
                            <h4>${name}</h4>
                            <div class="file-meta">${formatSize(file.file_size || file.size)} • ${formatDate(file.created_at || file.created)}</div>
                        </div>
                        <div class="file-actions">
                            <button class="action-btn play-btn" data-history-url="${escapeHtml(fileUrl)}" data-history-name="${name}">
                                <i class="fas fa-play"></i> Play
                            </button>
                            <a class="action-btn download-btn" href="${escapeHtml(fileUrl)}" download>
                                <i class="fas fa-download"></i> Download
                            </a>
                        </div>
                    </div>
                `;
            }).join("");
        } catch (error) {
            this.elements.myHistoryList.innerHTML = '<div class="empty-state">Не удалось загрузить историю</div>';
            this.notify?.show(`Ошибка загрузки истории: ${error.message}`, "error");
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
            await this.loadFiles();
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
            await this.loadFiles();
        } catch (error) {
            this.notify?.show(`Ошибка при удалении: ${error.message}`, "error");
        }
    }
}

export default HistoryModule;
