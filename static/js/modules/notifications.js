export class NotificationCenter {
    constructor(options = {}) {
        this.statusEl = options.statusEl || null;
        this.toastContainer = options.toastContainer || null;
        this.statusHideMs = options.statusHideMs || 6200;
        this.toastHideMs = options.toastHideMs || 4200;
        this.maxToasts = options.maxToasts || 4;
    }

    show(message, type = "info") {
        if (this.statusEl) {
            this.statusEl.className = `status-message status-${type}`;
            this.statusEl.innerHTML = message;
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
        toast.innerHTML = `
            <i class="fas ${iconMap[type] || iconMap.info} toast-icon"></i>
            <div class="toast-content">${message}</div>
        `;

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
