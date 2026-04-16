import EVENTS from "../core/Events.js";

export default class SynthesisCoordinator {
    constructor(options = {}) {
        this.stateManager = options.stateManager;
        this.eventBus = options.eventBus;
        this.notify = options.notify;
        this.elements = options.elements;
        this.resources = options.resources;
        this.synthesisTelemetry = options.synthesisTelemetry;
        this.frontendHealth = options.frontendHealth;
        this.updateSynthesisButtonState = options.updateSynthesisButtonState;
        this.setStatus = options.setStatus;
        this.updateSynthesisHint = options.updateSynthesisHint;
        this.updateResultCard = options.updateResultCard;
        this.setResultRuntimeWarnings = options.setResultRuntimeWarnings;
        this.safeGetState = options.safeGetState;
        this.safeSetState = options.safeSetState;
        this.renderHealthIndicatorUI = options.renderHealthIndicatorUI;
        this.updatePartialSynthesisBadge = options.updatePartialSynthesisBadge;
        this.clearSynthesisStarted = options.clearSynthesisStarted;
        this.reportFrontendEvent = options.reportFrontendEvent;
        this.history = options.history;
        this.updateCharCount = options.updateCharCount;
        this.synthesisModule = options.synthesisModule || null;
        this._processingSafetyTimer = null;
        this._statusSuccessTimer = null;

        this._unsubscribe = [];
        this._bindEvents();
    }

    _bindEvents() {
        if (!this.eventBus?.on) return;
        this._unsubscribe.push(
            this.eventBus.on(EVENTS.SYNTHESIS.SUCCESS, () => {
                this.onSynthesisSuccess();
            })
        );
        this._unsubscribe.push(
            this.eventBus.on(EVENTS.SYNTHESIS.ERROR, (payload = {}) => {
                if (payload?.aborted) return;
                const humanMessage = String(payload?.message || "Synthesis failed");
                this.onSynthesisError(humanMessage);
                this.reportFrontendEvent?.({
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
        if (typeof text === "string" && this.elements?.text) {
            this.elements.text.value = text;
            this.updateCharCount?.();
        }
        if (options?.event) {
            return this.synthesisModule?.handleSubmit?.(options.event);
        }
        this.elements?.ttsForm?.requestSubmit?.();
        return undefined;
    }

    setProcessing(value) {
        this.stateManager?.set?.("isProcessing", Boolean(value));
        if (value) {
            this.stateManager?.set?.("lastSynthesisMeta", { ssmlEnabled: false, ssmlAuto: false });
            clearTimeout(this._statusSuccessTimer);
            this._statusSuccessTimer = null;
            clearTimeout(this._processingSafetyTimer);
            this.setStatus?.("processing", "Синтез...");
            this._processingSafetyTimer = setTimeout(() => {
                console.warn("[Safety] Processing timeout — force reset");
                this.setProcessing(false);
                this.notify?.show("Синтез завис. Попробуйте снова.", "error");
                try {
                    this.resources?.currentController?.abort();
                } catch {
                    /* ignore */
                }
            }, 5 * 60 * 1000);
        } else {
            clearTimeout(this._processingSafetyTimer);
            this._processingSafetyTimer = null;
        }
        this.updateSynthesisButtonState?.();
    }

    onProcessingEnd() {
        if (!this.synthesisTelemetry?.completed) {
            this.setStatus?.("idle", "Готово к синтезу");
        }
        this.updateSynthesisHint?.();
    }

    onSynthesisSuccess() {
        if (this.frontendHealth) {
            this.frontendHealth.lastSynthesisError = null;
        }
        this.setResultRuntimeWarnings?.([]);
        this.renderHealthIndicatorUI?.();
        clearTimeout(this._statusSuccessTimer);

        this.setStatus?.("success", "Готово!");
        this.updateResultCard?.({
            status: "success",
            message: "Синтез завершён успешно",
        });
        this.updateSynthesisHint?.();

        this._statusSuccessTimer = setTimeout(() => this.setStatus?.("idle", ""), 2000);
    }

    onSynthesisError(humanMessage) {
        clearTimeout(this._statusSuccessTimer);
        this._statusSuccessTimer = null;
        if (typeof this.setResultRuntimeWarnings === "function") {
            this.setResultRuntimeWarnings([humanMessage]);
        } else {
            const existing = this.safeGetState?.("resultCardWarnings", {
                preflight: [],
                runtime: [],
            }) || { preflight: [], runtime: [] };
            this.safeSetState?.("resultCardWarnings", {
                ...existing,
                runtime: [humanMessage],
            });
        }
        if (this.frontendHealth) {
            this.frontendHealth.lastSynthesisError = {
                message: humanMessage,
                ts: new Date().toISOString(),
            };
        }
        this.renderHealthIndicatorUI?.();
        this.setStatus?.("error", `Ошибка: ${humanMessage}`);
        this.updateResultCard?.({
            status: "error",
            message: humanMessage,
        });
        this.updateSynthesisHint?.();
    }

    handlePartialSynthesisUi({ active, message } = {}) {
        this.updatePartialSynthesisBadge?.(Boolean(active), message || "");
        if (active && this.eventBus?.emit) {
            this.eventBus.emit("synthesis:partial", {
                ts: Date.now(),
                message: message || "",
            });
        }
    }

    handleSynthesisDone() {
        this.onProcessingEnd();
        this.clearSynthesisStarted?.();
        if (this.synthesisTelemetry) {
            this.synthesisTelemetry.startedAt = null;
        }
        this.history?.loadAll?.();
        this.updateCharCount?.();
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
