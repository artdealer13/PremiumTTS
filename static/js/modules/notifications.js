export class NotificationCenter {
    constructor(options = {}) {
        this.statusEl = options.statusEl || null;
        this.toastContainer = options.toastContainer || null;
        this.statusHideMs = options.statusHideMs || 6200;
        this.toastHideMs = options.toastHideMs || 4200;
        this.maxToasts = options.maxToasts || 4;
    }

    show(message, type = "info", options = {}) {
        if (this.statusEl) {
            this.statusEl.className = `status-message status-${type}`;
            this.statusEl.textContent = message;
        }

        if (!this.toastContainer) return;

        const iconMap = {
            success: "fa-circle-check",
            error: "fa-circle-xmark",
            warning: "fa-triangle-exclamation",
            info: "fa-circle-info",
        };

        const toast = document.createElement("div");
        toast.className = `toast ${type}`;
        toast.setAttribute("role", type === "error" ? "alert" : "status");

        const icon = document.createElement("i");
        icon.className = `fas ${iconMap[type] || iconMap.info} toast-icon`;
        const content = document.createElement("div");
        content.className = "toast-content";
        content.textContent = message;
        toast.appendChild(icon);
        toast.appendChild(content);

        if (options.actionLabel && typeof options.onAction === "function") {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className =
                "toast-action-btn ml-2 shrink-0 rounded-md border border-white/20 px-2 py-1 text-xs hover:bg-white/10";
            btn.textContent = options.actionLabel;
            btn.addEventListener("click", (e) => {
                e.stopPropagation();
                try {
                    options.onAction();
                } catch {
                    /* ignore */
                }
            });
            toast.appendChild(btn);
        }

        this.toastContainer.appendChild(toast);

        const timeout = type === "error" || type === "warning"
            ? this.statusHideMs
            : this.toastHideMs;

        setTimeout(() => {
            toast.classList.add("hide");
            setTimeout(() => toast.remove(), 220);
        }, timeout);

        while (this.toastContainer.children.length > this.maxToasts) {
            this.toastContainer.firstElementChild?.remove();
        }
    }
}

export default NotificationCenter;
