export function logFrontend(apiClient, level, event, message, details = null, source = "browser", meta = {}) {
    const payload = {
        level,
        source,
        event,
        message,
        details,
        url: window.location.href,
        ts: new Date().toISOString(),
        ...meta,
    };

    const marker = `[FRONTEND/${String(level || "info").toUpperCase()}]`;
    if (level === "fatal" || level === "error") {
        console.error(marker, event, message, details || "");
    } else if (level === "warning") {
        console.warn(marker, event, message, details || "");
    } else {
        console.info(marker, event, message, details || "");
    }

    return apiClient.logFrontend(payload).catch((error) => {
        console.warn("[FRONTEND/WARN] failed to send frontend log", error?.message || error);
    });
}

export function reportFrontendEvent(app, sessionId, raw = {}) {
    const base = {
        route: window.location.pathname,
        session_id: sessionId,
        ts: new Date().toISOString(),
        source: raw.source || "browser",
    };
    const payload = { ...base, ...raw };
    const {
        event = "frontend_event",
        source = "browser",
        severity = "info",
        message = "",
        route,
        session_id,
        request_id,
        ts,
        data,
        details,
        ...extraData
    } = payload;

    return app.logFrontend(
        severity,
        event,
        message,
        details ?? data ?? extraData,
        source,
        {
            route,
            session_id,
            request_id,
            ts,
            data: data ?? details ?? extraData,
        }
    );
}

export function validateBeforeSynthesis(app, maxTextLength) {
    const errors = [];
    const text = (app.elements.text?.value || "").trim();
    if (!text) errors.push({ field: "text", message: "Введите текст для синтеза." });
    if (text.length > maxTextLength) {
        errors.push({ field: "text", message: `Текст слишком длинный (макс. ${maxTextLength} символов).` });
    }
    const mixedPayload = app.stateManager.get("mixedLanguagePayload") ?? app.stateManager.get("mixedLanguageMode");
    if (mixedPayload && (!app.stateManager.get("selectedVoiceRu") || !app.stateManager.get("selectedVoiceEn"))) {
        errors.push({ field: "voice", message: "Выберите голос для русского и для английского." });
    }
    if (!mixedPayload && !app.stateManager.get("selectedVoice")) {
        errors.push({ field: "voice", message: "Выберите голос." });
    }
    if (typeof navigator !== "undefined" && !navigator.onLine) {
        errors.push({ field: "api", message: "Для синтеза нужно подключение к интернету." });
    }
    return { valid: errors.length === 0, errors };
}

export function applyValidationFailure(app, gate) {
    const first = gate.errors?.[0];
    if (!first) return;
    app.notify?.show(first.message, "error");
    if (first.field === "text" && app.elements.text) {
        app.elements.text.classList.add("field-error-shake");
        setTimeout(() => app.elements.text?.classList.remove("field-error-shake"), 2000);
        app.elements.text.scrollIntoView({ behavior: "smooth", block: "center" });
    }
    if (first.field === "voice") {
        app.elements.voiceSelectRu?.scrollIntoView({ behavior: "smooth", block: "center" });
        app.elements.voiceSelectRu?.focus();
    }
    if (first.field === "synthesis" && app.elements.synthesisBtn) {
        app.elements.synthesisBtn.classList.add("btn-shake");
        setTimeout(() => app.elements.synthesisBtn?.classList.remove("btn-shake"), 400);
    }
}

export function onSynthesisTelemetryStart(app, data = {}) {
    app.markSynthesisStarted();
    app.synthesisTelemetry.startedAt = Date.now();
    app.synthesisTelemetry.textLength = data.textLength || 0;
    app.synthesisTelemetry.language = app.stateManager.get("currentLanguage");
    app.synthesisTelemetry.completed = false;
    app.reportFrontendEvent({
        event: "synthesis_started",
        severity: "info",
        data: {
            length: data.textLength || 0,
            language: app.stateManager.get("currentLanguage"),
        },
    });
}

export function applyGlobalProcessingLock(isProcessing) {
    const locked = Boolean(isProcessing);
    const controls = document.querySelectorAll(
        [
            "#synthesisBtn",
            "#resultDeleteBtn",
            ".cleanup-btn",
            "#uploadBtn",
            "[data-remove-key]",
            "[data-retry-key]",
            "[data-action='cleanup']",
            "[data-action='delete-all']",
            "[onclick*='cleanupFiles']",
            "[onclick*='deleteAllFiles']",
        ].join(",")
    );

    controls.forEach((control) => {
        if (control.id === "cancelBtn") return;
        if (control instanceof HTMLButtonElement) {
            control.disabled = locked;
        }
        control.setAttribute("aria-disabled", locked ? "true" : "false");
        control.classList.toggle("disabled", locked);
    });
}

export function updateSynthesisButtonState(app) {
    const p = app.stateManager.get("isProcessing");
    const btn = app.elements.synthesisBtn;
    const spinner = app.elements.synthesisBtnSpinner;
    const label = app.elements.synthesisBtnLabel;
    const cancelBtn = document.getElementById("cancelBtn");
    if (btn) {
        btn.disabled = Boolean(p);
        btn.classList.toggle("processing", p);
        btn.setAttribute("aria-busy", p ? "true" : "false");
    }
    spinner?.classList.toggle("hidden", !p);
    if (label) label.textContent = p ? "Синтез..." : "Синтезировать";
    if (cancelBtn) {
        cancelBtn.hidden = !p;
        cancelBtn.toggleAttribute("hidden", !p);
    }
    app.applyGlobalProcessingLock(Boolean(p));
    app.updateSynthesisHint();
}

export function reportAbandonedSynthesisIfAny(app) {
    const started = sessionStorage.getItem("synthesis_started");
    if (!started) return;

    const startedAt = Number(started);
    if (Number.isFinite(startedAt)) {
        app.reportFrontendEvent({
            event: "synthesis_abandoned",
            source: "browser",
            severity: "warn",
            abandoned_after_ms: Date.now() - startedAt,
        });
    }
    sessionStorage.removeItem("synthesis_started");
}

export function retrySynthesisFromHistory(app, item) {
    const text = String(item?.textPreview || item?._textFromStorage || "").trim();
    if (!text) {
        app.notify?.show("Нет текста для повтора синтеза", "warning");
        return;
    }

    if (app.elements.text) {
        app.elements.text.value = text;
        app.updateCharCount();
    }

    const voiceRaw = String(item?.voiceLabel || item?._voiceFromStorage || "").trim();
    if (voiceRaw.includes("|")) {
        const [ruVoice, enVoice] = voiceRaw.split("|");
        app.applyMixedLanguageUI(true);
        if (ruVoice) app.selectVoiceRu(ruVoice, { render: false });
        if (enVoice) app.selectVoiceEn(enVoice, { render: false });
    } else if (voiceRaw) {
        app.applyMixedLanguageUI(false);
        app.selectVoice(voiceRaw, { render: false });
    }

    app.renderVoices();
    app.notify?.show("Запущен повторный синтез", "info");
    app.synthesisCoordinator.startSynthesis();
}

export function syncSynthesisMetaSummary(app) {
    const meta = document.getElementById("synthesisMetaSummary");
    if (!meta) return;
    const fmtRaw = app.elements.format?.value || "mp3";
    const fmt = fmtRaw === "oggopus" ? "OGG" : fmtRaw === "lpcm" ? "LPCM" : "MP3";
    const srRaw = app.elements.sampleRate?.value || "48000";
    const sr = srRaw === "48000" ? "48 kHz" : srRaw === "16000" ? "16 kHz" : "8 kHz";
    const speed = app.elements.speed?.value || "1.0";
    meta.textContent = `${fmt} · ${sr} · ${speed}x`;

    const qFmt = document.getElementById("quickFormat");
    const qSr = document.getElementById("quickSampleRate");
    if (qFmt) qFmt.value = fmtRaw;
    if (qSr) qSr.value = srRaw;
}

export function notifyFrontendHealth(app, kind, data = {}) {
    const now = new Date().toISOString();
    if (kind === "ok") {
        app.frontendHealth.lastApi = {
            path: data.path,
            status: data.status,
            ok: true,
            at: now,
        };
    } else if (kind === "http_error") {
        app.frontendHealth.lastApi = {
            path: data.path,
            status: data.status,
            ok: false,
            at: now,
        };
    } else if (kind === "network") {
        app.frontendHealth.lastNetworkError = {
            path: data.path,
            message: data.message,
            at: now,
        };
    }
    app.renderHealthIndicatorUI();
}

export function updatePartialSynthesisBadge(app, active, message = "") {
    if (app.resultCard?.updatePartialSynthesisBadge) {
        return app.resultCard.updatePartialSynthesisBadge(active, message);
    }
    const badge = document.getElementById("partialSynthesisBadge");
    if (!badge) return null;

    if (active) {
        badge.classList.remove("hidden");
        badge.removeAttribute("hidden");
        app.updateResultCard({ status: "partial", message: message || "Синтез частично завершен" });
    } else {
        badge.classList.add("hidden");
        badge.setAttribute("hidden", "");
    }
    return null;
}

export function markFrontendBroken(app, level, event, message, details = null) {
    app.frontendHealth.broken = true;
    app.frontendHealth.errorCount += 1;
    app.frontendHealth.lastError = {
        event,
        message,
        ts: new Date().toISOString(),
    };
    app.renderHealthIndicatorUI();
    app.reportFrontendEvent({
        event,
        source: "browser",
        severity: level,
        message,
        data: details,
    });
}
