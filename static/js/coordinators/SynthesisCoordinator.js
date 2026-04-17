import EVENTS from "../core/Events.js";

export default class SynthesisCoordinator {
    constructor(options = {}) {
        this.app = options.app;
        this.synthesisModule = options.synthesisModule || null;
        this._processingSafetyTimer = null;
        this._statusSuccessTimer = null;

        this._unsubscribe = [];
        this._bindEvents();
    }

    _bindEvents() {
        if (!this.app?.eventBus?.on) return;
        this._unsubscribe.push(
            this.app.eventBus.on(EVENTS.SYNTHESIS.SUCCESS, () => {
                this.onSynthesisSuccess();
            })
        );
        this._unsubscribe.push(
            this.app.eventBus.on(EVENTS.SYNTHESIS.ERROR, (payload = {}) => {
                if (payload?.aborted) return;
                const humanMessage = String(payload?.message || "Synthesis failed");
                this.onSynthesisError(humanMessage);
                this.app?.reportFrontendEvent?.({
                    event: "synthesis_failed",
                    severity: "error",
                    data: {
                        message: humanMessage,
                        code: payload?.code || null,
                    },
                });
            })
        );
    }

    attachSynthesisModule(synthesisModule) {
        this.synthesisModule = synthesisModule;
    }

    startSynthesis(text, options = {}) {
        if (typeof text === "string" && this.app?.elements?.text) {
            this.app.elements.text.value = text;
            this.app?.updateCharCount?.();
        }
        if (options?.event) {
            return this.synthesisModule?.handleSubmit?.(options.event);
        }
        this.app?.elements?.ttsForm?.requestSubmit?.();
        return undefined;
    }

    setProcessing(value) {
        this.app?.stateManager?.set?.("isProcessing", Boolean(value));
        if (value) {
            this.app?.stateManager?.set?.("lastSynthesisMeta", { ssmlEnabled: false, ssmlAuto: false });
            clearTimeout(this._statusSuccessTimer);
            this._statusSuccessTimer = null;
            clearTimeout(this._processingSafetyTimer);
            this.app?.setStatus?.("processing", "Синтез...");
            this._processingSafetyTimer = setTimeout(() => {
                console.warn("[Safety] Processing timeout — force reset");
                this.setProcessing(false);
                this.app?.notify?.show("Синтез завис. Попробуйте снова.", "error");
                try {
                    this.app?.resources?.currentController?.abort();
                } catch {
                    /* ignore */
                }
            }, 5 * 60 * 1000);
        } else {
            clearTimeout(this._processingSafetyTimer);
            this._processingSafetyTimer = null;
        }
        this.app?.updateSynthesisButtonState?.();
    }

    onProcessingEnd() {
        if (!this.app?.synthesisTelemetry?.completed) {
            this.app?.setStatus?.("idle", "Готово к синтезу");
        }
        this.app?.updateSynthesisHint?.();
    }

    onSynthesisSuccess() {
        if (this.app?.frontendHealth) {
            this.app.frontendHealth.lastSynthesisError = null;
        }
        this.app?.setResultRuntimeWarnings?.([]);
        this.app?.renderHealthIndicatorUI?.();
        clearTimeout(this._statusSuccessTimer);

        this.app?.setStatus?.("success", "Готово!");
        this.app?.updateResultCard?.({
            status: "success",
            message: "Синтез завершён успешно",
        });
        this.app?.updateSynthesisHint?.();

        this._statusSuccessTimer = setTimeout(() => this.app?.setStatus?.("idle", ""), 2000);
    }

    onSynthesisError(humanMessage) {
        clearTimeout(this._statusSuccessTimer);
        this._statusSuccessTimer = null;
        if (typeof this.app?.setResultRuntimeWarnings === "function") {
            this.app.setResultRuntimeWarnings([humanMessage]);
        } else {
            const existing = this.app?.safeGetState?.("resultCardWarnings", {
                preflight: [],
                runtime: [],
            }) || { preflight: [], runtime: [] };
            this.app?.safeSetState?.("resultCardWarnings", {
                ...existing,
                runtime: [humanMessage],
            });
        }
        if (this.app?.frontendHealth) {
            this.app.frontendHealth.lastSynthesisError = {
                message: humanMessage,
                ts: new Date().toISOString(),
            };
        }
        this.app?.renderHealthIndicatorUI?.();
        this.app?.setStatus?.("error", `Ошибка: ${humanMessage}`);
        this.app?.updateResultCard?.({
            status: "error",
            message: humanMessage,
        });
        this.app?.updateSynthesisHint?.();
    }

    handlePartialSynthesisUi({ active, message } = {}) {
        this.app?.updatePartialSynthesisBadge?.(Boolean(active), message || "");
        if (active && this.app?.eventBus?.emit) {
            this.app.eventBus.emit("synthesis:partial", {
                ts: Date.now(),
                message: message || "",
            });
        }
    }

    handleSynthesisDone() {
        this.onProcessingEnd();
        this.app?.clearSynthesisStarted?.();
        if (this.app?.synthesisTelemetry) {
            this.app.synthesisTelemetry.startedAt = null;
        }
        this.app?.history?.loadAll?.();
        this.app?.updateCharCount?.();
    }

    dispose() {
        this._unsubscribe.forEach((off) => {
            try {
                off?.();
            } catch {
                /* ignore */
            }
        });
        this._unsubscribe = [];
        clearTimeout(this._processingSafetyTimer);
        clearTimeout(this._statusSuccessTimer);
        this._processingSafetyTimer = null;
        this._statusSuccessTimer = null;
    }
}
