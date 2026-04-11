export function installAppShell(app, elements = {}, notify = null) {
    let initialized = false;
    let mediaQuery = null;
    let syncPadHandler = null;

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

    return {
        syncConnectivityState,
        destroy() {
            window.removeEventListener("online", onOnline);
            window.removeEventListener("offline", onOffline);
            if (mediaQuery && layoutSyncHandler) {
                mediaQuery.removeEventListener?.("change", layoutSyncHandler);
            }
        },
    };
}

export default installAppShell;