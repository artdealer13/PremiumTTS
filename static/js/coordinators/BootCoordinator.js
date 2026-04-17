const FRONTEND_BUILD = "20260409-voicesfix1";

const BOOT_PROGRESS_STEPS = ["health", "voices", "files", "ready"];

const BOOT_PROGRESS_META = {
    health: { percent: 25, label: "Проверяем доступность API (health)..." },
    voices: { percent: 55, label: "Загружаем голоса (voices)..." },
    files: { percent: 80, label: "Синхронизируем файлы и историю..." },
    ready: { percent: 100, label: "Фронтенд готов к синтезу" },
};

export default class BootCoordinator {
    constructor(options = {}) {
        this.app = options.app;
        this.apiClient = options.apiClient;
    }

    initializeBootDiagnostics() {
        window.__magnoliaFrontendBuild = FRONTEND_BUILD;
        console.info(`[Magnolia Frontend] build=${FRONTEND_BUILD}`);
        window.__magnoliaBootQuietUntil = Date.now() + 6_000;
    }

    setupFrontendDiagnostics() {
        this.app?.logFrontend?.("info", "app_init", "Frontend diagnostics initialized", {
            href: window.location.href,
        });

        window.addEventListener("error", (event) => {
            this.markFrontendBroken(
                "fatal",
                "frontend_boot_fail",
                event?.message || "Unhandled window error",
                {
                    stack: event?.error?.stack || null,
                    filename: event?.filename || null,
                    line: event?.lineno || null,
                    col: event?.colno || null,
                    reason: null,
                    userAgent: navigator.userAgent,
                    url: window.location.href,
                }
            );
        });

        window.addEventListener("unhandledrejection", (event) => {
            const reason = event?.reason;
            const message = reason?.message || String(reason || "Unhandled promise rejection");
            this.markFrontendBroken("fatal", "frontend_boot_fail", message, {
                reason: String(event?.reason),
                stack: event?.reason?.stack || null,
                filename: null,
                line: null,
                col: null,
                userAgent: navigator.userAgent,
                url: window.location.href,
            });
        });
    }

    markFrontendBroken(level, event, message, details = null) {
        this.app.frontendHealth.broken = true;
        this.app.frontendHealth.errorCount += 1;
        this.app.frontendHealth.lastError = {
            event,
            message,
            ts: new Date().toISOString(),
        };
        window.__frontendBroken = true;
        this.renderHealthIndicatorUI();
        this.app?.reportFrontendEvent?.({
            event,
            source: "browser",
            severity: level,
            message,
            data: details,
        });
    }

    updateBootProgress(step) {
        const wrap = this.app?.elements?.bootProgress;
        const fill = this.app?.elements?.bootProgressFill;
        const label = this.app?.elements?.bootProgressLabel;
        const percentEl = this.app?.elements?.bootProgressPercent;
        if (!wrap || !fill || !label || !percentEl) return;

        const meta = BOOT_PROGRESS_META[step] || BOOT_PROGRESS_META.health;
        wrap.classList.remove("hidden");
        wrap.removeAttribute("aria-hidden");
        fill.style.width = `${meta.percent}%`;
        label.textContent = meta.label;
        percentEl.textContent = `${meta.percent}%`;

        const stepIndex = Math.max(0, BOOT_PROGRESS_STEPS.indexOf(step));
        wrap.querySelectorAll("[data-boot-step]").forEach((node) => {
            const nodeStep = node.getAttribute("data-boot-step");
            const nodeIndex = BOOT_PROGRESS_STEPS.indexOf(nodeStep);
            node.classList.toggle("is-active", nodeIndex === stepIndex);
            node.classList.toggle("is-done", nodeIndex >= 0 && nodeIndex < stepIndex);
        });
    }

    hideBootProgress() {
        const wrap = this.app?.elements?.bootProgress;
        if (!wrap) return;
        wrap.classList.add("hidden");
        wrap.setAttribute("aria-hidden", "true");
    }

    renderHealthIndicatorUI() {
        const dot = document.getElementById("frontendHealthDot");
        const label = document.getElementById("frontendHealthLabel");
        if (!dot || !label) return;

        if (typeof navigator !== "undefined" && !navigator.onLine) {
            dot.className = "unified-status-badge__dot frontend-health-dot frontend-health-dot--offline";
            label.textContent = "Офлайн";
            return;
        }

        let level = "ok";
        if (this.app.frontendHealth.broken) {
            level = "error";
        } else if (this.app.frontendHealth.lastNetworkError) {
            const t = Date.parse(this.app.frontendHealth.lastNetworkError.at);
            if (Number.isFinite(t) && Date.now() - t < 120_000) level = "warn";
        } else if (this.app.frontendHealth.lastApi && this.app.frontendHealth.lastApi.ok === false) {
            level = this.app.frontendHealth.lastApi.status >= 500 ? "error" : "warn";
        } else if (this.app.frontendHealth.lastSynthesisError) {
            const t = Date.parse(this.app.frontendHealth.lastSynthesisError.ts);
            if (Number.isFinite(t) && Date.now() - t < 90_000) level = "warn";
        }

        const mod = Object.values(this.app.frontendHealth.modules || {}).some((s) => s !== "ok");
        if (mod) level = level === "ok" ? "warn" : level;

        dot.className = `unified-status-badge__dot frontend-health-dot frontend-health-dot--${level}`;
        if (level === "ok") {
            label.textContent = "Онлайн";
        } else if (level === "warn") {
            label.textContent = "Частично";
        } else {
            label.textContent = "Сервис недоступен";
        }
    }

    async refreshFrontendStatus(options = {}) {
        const silent = Boolean(options?.silent);
        try {
            const st = await this.apiClient.getFrontendStatus({ silent });
            const fe = st?.frontend;
            if (fe && typeof fe.broken === "boolean") {
                this.app.frontendHealth.lastAuthHint = fe.broken ? "диагностика: broken" : "ok";
            }
        } catch {
            this.app.frontendHealth.lastAuthHint = "—";
        }
    }
}
