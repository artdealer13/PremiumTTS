/**
 * HistoryCoordinator — управление историей файлов
 * Отвечает за: загрузку/рендер истории, undo, retry, статистика
 */

export default class HistoryCoordinator {
    constructor(options = {}) {
        this.stateManager = options.stateManager;
        this.notify = options.notify;
        this.historyModule = options.historyModule;
        this.api = options.api;
    }

    /**
     * Основные методы делегирования к HistoryModule
     */
    loadAll() {
        return this.historyModule?.loadAll?.();
    }

    bind() {
        return this.historyModule?.bind?.();
    }

    loadStats() {
        return this.historyModule?.loadStats?.();
    }

    /**
     * Работа с историей
     */
    removeWithUndo(key) {
        return this.historyModule?.removeWithUndo?.(key);
    }

    undoRemove(key) {
        return this.historyModule?.undoRemove?.(key);
    }

    async cleanupFiles(days) {
        return this.historyModule?.cleanupFiles?.(days);
    }

    async deleteAllFiles() {
        return this.historyModule?.deleteAllFiles?.();
    }

    retryFromHistory(key) {
        return this.historyModule?.retryFromHistory?.(key);
    }

    /**
     * Внутренние методы HistoryModule для прямого доступа если нужен
     */
    getItemByKey(key) {
        return this.historyModule?.getItemByKey?.(key);
    }

    getCardNodeByKey(key) {
        return this.historyModule?.getCardNodeByKey?.(key);
    }

    pauseAllPlayersExcept(key) {
        return this.historyModule?.pauseAllPlayersExcept?.(key);
    }

    teardownPlayers() {
        return this.historyModule?.teardownPlayers?.();
    }

    dispose() {
        this.teardownPlayers();
    }
}
