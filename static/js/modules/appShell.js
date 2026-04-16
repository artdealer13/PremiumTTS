import eventBus from "../core/EventBus.js";
import EVENTS from "../core/Events.js";
import stateManager from "../core/StateManager.js";

export function installAppShell(app, elements = {}, notify = null) {
    const uiState = app?.stateManager || stateManager;
    let initialized = false;
    let mediaQuery = null;
    let syncPadHandler = null;
    const subscriptions = [];

    const syncConnectivityState = () => {
        const offline = typeof navigator !== "undefined" && !navigator.onLine;
        const wasOffline = Boolean(app.state?.isOffline);
        app.state.isOffline = offline;

        const appShell = elements.appShell;
        const onlineShell = elements.onlineAppShell;
        const offlineShell = elements.offlineShell;

        document.body.classList.toggle("app-state-offline", offline);
        appShell?.classList.toggle("app-shell--offline", offline);

        if (onlineShell) {
            onlineShell.hidden = offline;
            onlineShell.setAttribute("aria-hidden", String(offline));
        }

        if (offlineShell) {
            offlineShell.hidden = !offline;
            offlineShell.setAttribute("aria-hidden", String(!offline));
        }

        if (elements.offlineShellStatus) {
            elements.offlineShellStatus.textContent = offline
                ? "Сеть недоступна. Синтез, обновление голосов и серверная история скрыты до восстановления подключения."
                : "Сеть восстановлена. Можно вернуться к обычной работе.";
        }

        app.renderHealthIndicatorUI?.();

        if (!initialized) {
            initialized = true;
            return;
        }

        if (wasOffline === offline) return;

        if (offline) {
            notify?.show("Офлайн-режим активен: доступны только локальные действия.", "warning");
            return;
        }

        notify?.show("Подключение восстановлено", "success");
        app.loadVoices?.();
        app.history?.loadAll?.();
        app.pingApiHealth?.();
    };

    const syncBodyLayout = () => {
        mediaQuery = window.matchMedia("(max-width: 767px)");
        syncPadHandler = () => {
            document.body.classList.toggle("synthesis-sticky-pad", mediaQuery.matches);
        };
        syncPadHandler();
        mediaQuery.addEventListener?.("change", syncPadHandler);
        return syncPadHandler;
    };

    syncConnectivityState();
    const layoutSyncHandler = syncBodyLayout();

    const onOnline = () => syncConnectivityState();
    const onOffline = () => syncConnectivityState();
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);

    const setSynthesisActive = (active) => {
        document.body.classList.toggle("app-state-synthesis-active", Boolean(active));
        elements.appShell?.classList.toggle("app-shell--synthesis-active", Boolean(active));
    };

    const applyProgressUI = (payload = {}) => {
        const fillEl = document.getElementById("progressFill");
        const textEl = document.getElementById("progressText");
        const etaEl = document.getElementById("estimatedTime");
        const chunkEl = elements.currentChunk;
        const totalEl = elements.totalChunks;
        const percentEl = elements.progressPercent;

        if (payload.percent != null) {
            const pct = Math.max(0, Math.min(100, payload.percent));
            if (fillEl) fillEl.style.width = `${pct}%`;
            if (percentEl) percentEl.textContent = `${Math.round(pct)}%`;
            if (textEl && !payload.text) {
                if (payload.totalChunks > 1 && pct < 100 && pct >= 15) {
                    textEl.textContent = `Обработка ${payload.chunkDone || 0} / ${payload.totalChunks || 0} фрагментов`;
                } else if (pct >= 100) {
                    textEl.textContent = "Готово!";
                }
            } else if (textEl && payload.text) {
                textEl.textContent = payload.text;
            }
        }

        if (payload.progress != null) {
            const pct = Math.max(0, Math.min(100, payload.progress));
            if (fillEl) fillEl.style.width = `${pct}%`;
            if (percentEl) percentEl.textContent = `${Math.round(pct)}%`;
            if (textEl) {
                const label = `Синтез... ${Math.round(pct)}% • ${payload.secondsElapsed || 0} сек • ~${payload.estimatedRemaining || 0} сек осталось • ${payload.chunkDone || 0}/${payload.totalChunks || 0} фрагмент`;
                textEl.textContent = label;
            }
            if (etaEl) {
                etaEl.classList.remove("estimated-time--hidden");
                etaEl.textContent = `≈ ${payload.estimatedRemaining || 0} сек · прошло ${payload.secondsElapsed || 0} сек`;
            }
        }

        if (chunkEl && payload.chunkDone != null) {
            chunkEl.textContent = String(payload.chunkDone);
        }
        if (totalEl && payload.totalChunks != null) {
            totalEl.textContent = String(payload.totalChunks);
        }
    };

    // Event -> State: synthesis contracts
    subscriptions.push(eventBus.on(EVENTS.SYNTHESIS.START, () => {
        uiState.set("synthesisActive", true);
    }));
    subscriptions.push(eventBus.on(EVENTS.SYNTHESIS.SUCCESS, (payload = {}) => {
        uiState.set("synthesisActive", false);
        uiState.set("lastSynthesisSuccess", payload);
    }));
    subscriptions.push(eventBus.on(EVENTS.SYNTHESIS.ERROR, (payload = {}) => {
        uiState.set("synthesisActive", false);
        uiState.set("lastSynthesisError", payload);
    }));
    subscriptions.push(eventBus.on(EVENTS.SYNTHESIS.STARTED, () => {
        uiState.set("synthesisActive", true);
    }));
    subscriptions.push(eventBus.on(EVENTS.SYNTHESIS.FINISHED, () => {
        uiState.set("synthesisActive", false);
    }));
    subscriptions.push(eventBus.on(EVENTS.SYNTHESIS.FAILED, () => {
        uiState.set("synthesisActive", false);
    }));
    subscriptions.push(eventBus.on(EVENTS.SYNTHESIS.CANCELLED, () => {
        uiState.set("synthesisActive", false);
    }));

    subscriptions.push(eventBus.on(EVENTS.SYNTHESIS.PROGRESS_SHOW, (payload = {}) => {
        uiState.set("synthesisProgressVisible", true);
        uiState.set("synthesisProgress", {
            totalChunks: payload.totalChunks || 0,
            chunkDone: 0,
            percent: 5,
            text: "Подключаюсь к серверу...",
        });
    }));

    subscriptions.push(eventBus.on(EVENTS.SYNTHESIS.PROGRESS_UPDATE, (payload = {}) => {
        uiState.set("synthesisProgress", payload);
    }));

    subscriptions.push(eventBus.on(EVENTS.SYNTHESIS.PROGRESS, (payload = {}) => {
        uiState.set("synthesisProgress", payload);
    }));

    subscriptions.push(eventBus.on(EVENTS.SYNTHESIS.PROGRESS_COMPLETE, (payload = {}) => {
        uiState.set("synthesisProgressComplete", payload);
    }));

    subscriptions.push(eventBus.on(EVENTS.SYNTHESIS.PROGRESS_ERROR, (payload = {}) => {
        uiState.set("synthesisProgressError", payload);
    }));

    subscriptions.push(eventBus.on(EVENTS.SYNTHESIS.PROGRESS_HIDE, () => {
        uiState.set("synthesisProgressVisible", false);
    }));

    // State -> UI: single place for UI reactions
    subscriptions.push(uiState.subscribe("synthesisActive", ({ newValue }) => {
        setSynthesisActive(newValue);
    }));

    subscriptions.push(uiState.subscribe("synthesisProgress", ({ newValue }) => {
        applyProgressUI(newValue || {});
    }));

    subscriptions.push(uiState.subscribe("synthesisProgressVisible", ({ newValue }) => {
        const section = elements.progressSection;
        if (!section) return;

        const visible = Boolean(newValue);
        if (visible) {
            const fillEl = document.getElementById("progressFill");
            if (fillEl) fillEl.classList.remove("progress-fill--error");
            section.classList.remove("progress-section--fadeout");
            section.classList.remove("hidden");
            return;
        }

        if (section.classList.contains("hidden")) return;
        section.classList.add("progress-section--fadeout");
        setTimeout(() => {
            section.classList.add("hidden");
            section.classList.remove("progress-section--fadeout");
        }, 260);
    }));

    subscriptions.push(uiState.subscribe("synthesisProgressComplete", ({ newValue }) => {
        const fillEl = document.getElementById("progressFill");
        if (fillEl && newValue?.pulse) {
            fillEl.classList.add("progress-fill--done-pulse");
            setTimeout(() => fillEl.classList.remove("progress-fill--done-pulse"), 600);
        }
    }));

    subscriptions.push(uiState.subscribe("synthesisProgressError", ({ newValue }) => {
        const fillEl = document.getElementById("progressFill");
        const textEl = document.getElementById("progressText");
        const etaEl = document.getElementById("estimatedTime");
        if (fillEl) {
            fillEl.style.width = "100%";
            fillEl.classList.toggle("progress-fill--error", !newValue?.isAbort);
        }
        if (textEl) {
            textEl.textContent = newValue?.isAbort ? "Отменено" : "Ошибка";
        }
        if (etaEl) etaEl.textContent = "";
    }));

    subscriptions.push(uiState.subscribe("lastSynthesisSuccess", ({ newValue }) => {
        if (newValue?.details) {
            notify?.show(`✅ ${newValue.details}`, "success");
        }
        if (newValue?.degradationMessage) {
            notify?.show(`ℹ️ ${newValue.degradationMessage}`, "warning");
        }
    }));

    subscriptions.push(uiState.subscribe("lastSynthesisError", ({ newValue }) => {
        const isAbort = Boolean(newValue?.aborted);
        const message = isAbort
            ? "Синтез отменён"
            : app?.synthesis?.humanReadableError?.(newValue?.message || "Ошибка синтеза")
                || "Ошибка синтеза";
        notify?.show(isAbort ? message : `❌ ${message}`, isAbort ? "warning" : "error");
    }));

    return {
        syncConnectivityState,
        destroy() {
            window.removeEventListener("online", onOnline);
            window.removeEventListener("offline", onOffline);
            subscriptions.forEach((unsubscribe) => {
                try {
                    unsubscribe?.();
                } catch {
                    /* ignore */
                }
            });
            if (mediaQuery && layoutSyncHandler) {
                mediaQuery.removeEventListener?.("change", layoutSyncHandler);
            }
        },
    };
}

export default installAppShell;