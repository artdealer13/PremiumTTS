/**
 * Sprint P1.1 — горячие клавиши
 */

const isMac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform || "");

export function formatShortcut() {
    return isMac ? "⌘↵" : "Ctrl+↵";
}

export function installKeyboardShortcuts(app) {
    const mod = isMac ? (e) => e.metaKey : (e) => e.ctrlKey;

    document.addEventListener(
        "keydown",
        (e) => {
            const t = e.target;
            const inTextarea = t && t.id === "text";

            if (e.key === "Escape") {
                const modal = document.getElementById("confirmModal");
                if (modal && !modal.classList.contains("hidden")) {
                    app.closeConfirmModal?.(false);
                    e.preventDefault();
                    return;
                }
                const ctrl = app.resources?.currentController;
                const isProcessing =
                    typeof app.stateManager?.get === "function"
                        ? Boolean(app.stateManager.get("isProcessing"))
                        : Boolean(app.state?.isProcessing);
                if (isProcessing && ctrl) {
                    ctrl.abort();
                    e.preventDefault();
                }
                return;
            }

            if (mod(e) && e.key === "Enter") {
                if (inTextarea || document.activeElement === document.body) {
                    e.preventDefault();
                    document.getElementById("ttsForm")?.requestSubmit();
                }
                return;
            }

            if (mod(e) && e.key === "s" && !inTextarea) {
                e.preventDefault();
                const dl = document.getElementById("audioDownloadBtn");
                if (dl && dl.href && dl.href !== "#") dl.click();
                return;
            }

            if (mod(e) && e.shiftKey && e.code === "KeyV") {
                e.preventDefault();
                navigator.clipboard?.readText?.().then((txt) => {
                    const el = document.getElementById("text");
                    if (el && txt) {
                        el.value = txt;
                        el.dispatchEvent(new Event("input", { bubbles: true }));
                        document.getElementById("ttsForm")?.requestSubmit();
                    }
                });
            }
        },
        true,
    );

    const audio = () => document.getElementById("audioPlayer");
    document.addEventListener("keydown", (e) => {
        const a = audio();
        if (!a || document.activeElement !== a) return;
        if (e.code === "Space") {
            e.preventDefault();
            if (a.paused) a.play();
            else a.pause();
        }
    });
}
