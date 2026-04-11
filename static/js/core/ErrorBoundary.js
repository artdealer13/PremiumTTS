import eventBus from "./EventBus.js";

export class ErrorBoundary {
    capture(error, context = {}) {
        const message = error?.message || String(error || "Unknown frontend error");
        const payload = {
            message,
            name: error?.name || "Error",
            stack: error?.stack || null,
            ...context,
            ts: Date.now(),
        };

        if (typeof window !== "undefined") {
            window.app?.reportFrontendEvent?.({
                event: context.event || "frontend_error",
                severity: context.severity || "error",
                source: "browser",
                data: payload,
            });
        }

        eventBus.emit("frontend:error", payload);

        if (context.notifyUser && typeof window !== "undefined") {
            window.app?.notify?.show?.(context.notifyUser, context.notifyLevel || "error");
        }
    }
}

export const errorBoundary = new ErrorBoundary();
export default errorBoundary;