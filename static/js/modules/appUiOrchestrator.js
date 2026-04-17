import { installKeyboardShortcuts, formatShortcut } from "./shortcuts.js";
import { installGlobalDragDrop } from "./dragDrop.js";
import { copyTextToClipboard, tryWebShareFile } from "./shareUi.js";
import * as settingsPersistence from "./settingsPersistence.js";

export function setupUploadHandlers(app, maxFileUploadBytes) {
    const uploadBtn = document.querySelector("#uploadBtn");
    const fileInput = document.querySelector("#textFile");
    const textEl = app.elements.text || document.querySelector("#text");

    if (!uploadBtn || !fileInput || !textEl) return;

    const setUploadLoading = (on) => {
        uploadBtn.disabled = Boolean(on);
        uploadBtn.classList.toggle("upload-btn--loading", Boolean(on));
        uploadBtn.setAttribute("aria-busy", on ? "true" : "false");
    };

    const finishRead = () => {
        setUploadLoading(false);
    };

    uploadBtn.addEventListener("click", () => {
        if (uploadBtn.disabled) return;
        app.log("file_upload_attempt", {
            element_id: "uploadBtn",
            text_len: (textEl.value || "").length,
            ts: Date.now(),
        });
        fileInput.click();
    });

    fileInput.addEventListener("change", (e) => {
        const file = e.target?.files?.[0];
        if (!file) return;

        if (file.size > maxFileUploadBytes) {
            app.notify?.show("Файл слишком большой (макс. 500 КБ)", "error");
            app.log("file_upload_rejected", {
                name: file.name,
                reason: "file_too_large",
                size: file.size,
                ts: Date.now(),
            });
            fileInput.value = "";
            return;
        }

        const ext = (file.name.split(".").pop() || "").toLowerCase();
        const allowed = ["txt", "srt", "ssml", "xml", "md"];
        if (!allowed.includes(ext)) {
            app.notify?.show("Неподдерживаемый формат (нужны .txt, .srt, .ssml, .xml, .md)", "warning");
            app.log("file_upload_rejected", {
                name: file.name,
                ext,
                reason: "unsupported_extension",
                ts: Date.now(),
            });
            fileInput.value = "";
            return;
        }

        setUploadLoading(true);
        textEl.classList.add("text-area--loading");
        textEl.value = "Загружаю файл…";

        const reader = new FileReader();
        reader.onload = (ev) => {
            try {
                textEl.classList.remove("text-area--loading");
                const content = typeof ev.target?.result === "string" ? ev.target.result : "";
                textEl.value = content;
                textEl.dispatchEvent(new Event("input", { bubbles: true }));
                app.updateCharCount();
                app.updateReaderPreview();

                const statusEl = document.getElementById("fileUploadStatus");
                if (statusEl) statusEl.textContent = `Файл: ${file.name}`;
                app.notify?.show(`Файл загружен: ${file.name}`, "success");

                app.log("file_loaded", {
                    name: file.name,
                    size: file.size,
                    type: file.type || "text/plain",
                    text_len: content.length,
                    ts: Date.now(),
                });
            } finally {
                finishRead();
            }
        };
        reader.onerror = () => {
            textEl.classList.remove("text-area--loading");
            app.notify?.show("Не удалось прочитать файл", "error");
            app.log("file_load_error", {
                name: file.name,
                size: file.size,
                ts: Date.now(),
            });
            finishRead();
        };

        reader.readAsText(file, "UTF-8");
        fileInput.value = "";
    });
}

export function setupConfirmModal(app) {
    const modal = document.getElementById("confirmModal");
    const cancelBtn = document.getElementById("confirmCancelBtn");
    const okBtn = document.getElementById("confirmOkBtn");
    if (!modal || !cancelBtn || !okBtn) return;

    cancelBtn.addEventListener("click", () => app.closeConfirmModal(false));
    okBtn.addEventListener("click", () => app.closeConfirmModal(true));
    modal.addEventListener("click", (e) => {
        if (e.target === modal) app.closeConfirmModal(false);
    });
}

export function openConfirmModal(app, { title = "Подтверждение", message = "Продолжить?", confirmText = "Подтвердить" } = {}) {
    const modal = document.getElementById("confirmModal");
    const titleEl = document.getElementById("confirmTitle");
    const messageEl = document.getElementById("confirmMessage");
    const okBtn = document.getElementById("confirmOkBtn");
    if (!modal || !titleEl || !messageEl || !okBtn) return Promise.resolve(false);

    titleEl.textContent = title;
    messageEl.textContent = message;
    okBtn.textContent = confirmText;
    modal.classList.remove("hidden");
    document.body.style.overflow = "hidden";

    const cancelBtn = document.getElementById("confirmCancelBtn");
    requestAnimationFrame(() => cancelBtn?.focus());

    const onKey = (ev) => {
        if (ev.key === "Escape") {
            ev.preventDefault();
            app.closeConfirmModal(false);
        }
    };
    document.addEventListener("keydown", onKey, true);
    app._confirmKeyHandler = onKey;

    return new Promise((resolve) => {
        app._confirmResolver = resolve;
    });
}

export function closeConfirmModal(app, confirmed) {
    const modal = document.getElementById("confirmModal");
    if (modal) modal.classList.add("hidden");
    document.body.style.overflow = "";
    if (app._confirmKeyHandler) {
        document.removeEventListener("keydown", app._confirmKeyHandler, true);
        app._confirmKeyHandler = null;
    }
    if (app._confirmResolver) {
        app._confirmResolver(Boolean(confirmed));
        app._confirmResolver = null;
    }
}

export function setupCancelHandler(app) {
    document.getElementById("cancelBtn")?.addEventListener("click", () => {
        const controller = app.resources?.currentController;
        if (app.stateManager.get("isProcessing") && controller) {
            controller.abort();
            app.log("synthesis_cancelled_by_user", { ts: Date.now() });
        }
    });
}

export function applyPillSelection(app, pill) {
    const group = pill.dataset.pillGroup;
    const value = pill.dataset.pillValue;
    if (!group || !value) return;

    if (group === "speed" && app.elements.speed) {
        app.elements.speed.value = value;
        app.elements.speed.dispatchEvent(new Event("input", { bubbles: true }));
    }

    if (group === "emotion" && app.elements.emotion) {
        app.elements.emotion.value = value;
        app.elements.emotion.dispatchEvent(new Event("change", { bubbles: true }));
    }

    if (group === "ssml") {
        const isActive = pill.classList.contains("is-active");
        pill.classList.toggle("is-active", !isActive);
        if (app.elements.useSsml) {
            const anySsmlActive = document.querySelectorAll('.ssml-pill[data-pill-group="ssml"].is-active').length > 0;
            app.elements.useSsml.checked = anySsmlActive;
            app.elements.useSsml.dispatchEvent(new Event("change", { bubbles: true }));
        }
        return;
    }

    app.syncPillsFromControls();
}

export function syncPillsFromControls(app) {
    const pills = Array.from(document.querySelectorAll(".ssml-pill"));
    if (!pills.length) return;

    const speedValue = app.elements.speed?.value || "1.0";
    const emotionValue = app.elements.emotion?.value || "neutral";

    pills.forEach((pill) => {
        const group = pill.dataset.pillGroup;
        const value = pill.dataset.pillValue;
        if (group === "speed") {
            pill.classList.toggle("is-active", value === speedValue);
        } else if (group === "emotion") {
            pill.classList.toggle("is-active", value === emotionValue);
        }
    });
}

export function renderHealthDetails(app) {
    const apiLine = document.getElementById("healthApiLine");
    const authLine = document.getElementById("healthAuthLine");
    const errLine = document.getElementById("healthErrLine");
    const pingLine = document.getElementById("healthPingLine");
    const la = app.frontendHealth.lastApi;
    if (apiLine) {
        apiLine.textContent = la
            ? `${la.path || "?"} -> ${la.status}${la.ok === false ? " (ошибка)" : ""}`
            : "-";
    }
    if (authLine) {
        authLine.textContent = app.frontendHealth.lastAuthHint || "-";
    }
    if (errLine) {
        const le = app.frontendHealth.lastError;
        const ne = app.frontendHealth.lastNetworkError;
        const se = app.frontendHealth.lastSynthesisError;
        const parts = [];
        if (ne) parts.push(`${ne.message || "сеть"} (${ne.path || "?"})`);
        if (le) parts.push(`${le.message || le.event}`);
        if (se) parts.push(`Синтез: ${se.message}`);
        errLine.textContent = parts.length ? parts.join(" · ") : "нет";
    }
    if (pingLine) {
        const p = app.frontendHealth.lastHealthPing;
        pingLine.textContent = p ? `${p.ok ? "ok" : "fail"} · ${p.at || ""}` : "-";
    }
}

export function setupFrontendHealthIndicator(app) {
    const btn = document.getElementById("frontendHealthBtn");
    const drop = document.getElementById("frontendHealthDropdown");
    if (!btn || !drop) return;
    btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const willOpen = drop.classList.contains("hidden");
        drop.classList.toggle("hidden");
        btn.setAttribute("aria-expanded", willOpen ? "true" : "false");
        if (willOpen) app.renderHealthDetails();
    });
    document.addEventListener("click", (e) => {
        if (drop.classList.contains("hidden")) return;
        if (drop.contains(e.target) || btn.contains(e.target)) return;
        drop.classList.add("hidden");
        btn.setAttribute("aria-expanded", "false");
    });
}

export async function pingApiHealth(app, apiClient, healthOkKey, options = {}) {
    const silent = Boolean(options?.silent);
    const skipStatus = Boolean(options?.skipStatus);
    if (typeof navigator !== "undefined" && !navigator.onLine) {
        app.frontendHealth.lastHealthPing = { ok: false, at: new Date().toISOString() };
        app.renderHealthIndicatorUI();
        return;
    }

    try {
        await apiClient.getHealth();
        app.frontendHealth.lastHealthPing = { ok: true, at: new Date().toISOString() };
        if (!sessionStorage.getItem(healthOkKey)) {
            sessionStorage.setItem(healthOkKey, "1");
            app.reportFrontendEvent({
                event: "health_check_ok",
                severity: "info",
                data: {},
            });
        }
        if (app._serverUnavailableToastShown) {
            app._serverUnavailableToastShown = false;
            app.notify?.show("Подключение восстановлено", "success");
        }
        if (!skipStatus) {
            await app.refreshFrontendStatus({ silent });
        }
    } catch {
        app.frontendHealth.lastHealthPing = { ok: false, at: new Date().toISOString() };
        if (!silent && !app._serverUnavailableToastShown) {
            app._serverUnavailableToastShown = true;
            app.notify?.show("Сервер недоступен", "error");
        }
    }
    app.renderHealthIndicatorUI();
}

export function applyMixedLanguageUI(app, enabled) {
    if (app.stateManager.get("mixedLanguageUI") === enabled) return;
    app.stateManager.set("mixedLanguageUI", enabled);
    app.stateManager.set("currentLanguage", enabled ? "en-US" : "ru-RU");
    try {
        navigator.vibrate?.(10);
    } catch {
        /* ignore */
    }
    if (app.elements.mixedLanguageCheckbox) {
        app.elements.mixedLanguageCheckbox.checked = enabled;
    }
    if (app.elements.headerEnToggle) {
        app.elements.headerEnToggle.checked = enabled;
    }
    app.syncMixedLanguagePayloadFromText();
    const text = document.getElementById("text")?.value || "";
    app.log("mixed_mode_toggle", {
        ui_mixed: app.stateManager.get("mixedLanguageUI"),
        payload_mixed: app.stateManager.get("mixedLanguagePayload"),
        language: app.stateManager.get("currentLanguage"),
        voice_ru: app.stateManager.get("selectedVoiceRu"),
        voice_en: app.stateManager.get("selectedVoiceEn"),
        text_has_mixed_chars: /[a-zA-Z]/.test(text) && /[а-яА-Я]/.test(text),
    });
    app.notify.show(app.stateManager.get("mixedLanguageUI") ? "🌐 Смешанный режим (RU+EN)" : "Один язык в интерфейсе", "info");
    app.updateSynthesisHint();
}

export async function shareCurrentAudio(app) {
    if (!app.resources.currentAudioUrl) {
        app.notify?.show("Сначала создайте аудио", "info");
        return;
    }

    const title = "Magnolia TTS";
    const text = `Готовое аудио: ${app.elements.audioFileName?.textContent || "audio"}`;
    const filename = app.resources.lastAudioFilename || "audio.mp3";

    try {
        if (app.resources.lastAudioBlob && await tryWebShareFile(app.resources.lastAudioBlob, filename, title)) {
            app.notify?.show("Файл отправлен", "success");
            return;
        }
    } catch {
        /* continue to fallback */
    }

    try {
        if (navigator.share) {
            await navigator.share({ title, text, url: app.resources.currentAudioUrl });
            app.notify?.show("Ссылка отправлена", "success");
            return;
        }
    } catch {
        /* continue to fallback */
    }

    try {
        await copyTextToClipboard(app.resources.currentAudioUrl);
        app.notify?.show("Ссылка скопирована", "success");
    } catch {
        app.notify?.show("Поделиться не удалось", "warning");
    }
}

export async function deleteCurrentAudio(app) {
    if (app.stateManager.get("isProcessing")) {
        app.notify?.show("Дождитесь завершения синтеза", "warning");
        return;
    }
    return app.resultCard.deleteCurrentAudio();
}

export function initSprint4Features(app) {
    try {
        installKeyboardShortcuts(app);
        installGlobalDragDrop(app);
    } catch (e) {
        console.warn("[Sprint4] shortcuts/dnd", e);
    }
    const hint = document.getElementById("synthesisShortcutHint");
    if (hint) hint.textContent = formatShortcut();
    const savedSpeed = settingsPersistence.loadSetting("speed", null);
    if (savedSpeed && app.elements.speed) app.elements.speed.value = String(savedSpeed);
    ["speed", "format", "sampleRate"].forEach((key) => {
        const el = document.getElementById(key);
        el?.addEventListener("change", () => settingsPersistence.saveSetting(key, el.value));
    });
}

export async function cleanupFiles(app, days) {
    if (app.stateManager.get("isProcessing")) {
        app.notify?.show("Во время синтеза очистка недоступна", "warning");
        return;
    }
    return app.history?.cleanupFiles(days, true);
}

export async function deleteAllFiles(app) {
    if (app.stateManager.get("isProcessing")) {
        app.notify?.show("Во время синтеза удаление недоступно", "warning");
        return;
    }
    return app.history?.deleteAllFiles(true);
}

export function initQuickSettingsPopoverInline(app, quickSettingsKey) {
    const btn = document.getElementById("quickSettingsBtn");
    const pop = document.getElementById("quickSettingsPopover");
    const summaryBtn = document.getElementById("synthesisMetaSummary");
    const qFmt = document.getElementById("quickFormat");
    const qSr = document.getElementById("quickSampleRate");
    if (!btn || !pop) return;

    const setExpanded = (expanded) => {
        const v = expanded ? "true" : "false";
        btn.setAttribute("aria-expanded", v);
        summaryBtn?.setAttribute("aria-expanded", v);
    };

    const close = () => {
        pop.classList.add("hidden");
        setExpanded(false);
    };

    const open = (via = "header_button") => {
        pop.classList.remove("hidden");
        setExpanded(true);
        if (!sessionStorage.getItem(quickSettingsKey)) {
            sessionStorage.setItem(quickSettingsKey, "1");
            app.reportFrontendEvent({
                event: "quick_settings_first_open",
                severity: "info",
                data: { via },
            });
        }
    };

    btn.addEventListener("click", (e) => {
        e.stopPropagation();
        if (pop.classList.contains("hidden")) open("header_button");
        else close();
    });

    summaryBtn?.addEventListener("click", () => {
        if (pop.classList.contains("hidden")) open("summary_strip");
        else close();
    });

    document.addEventListener("click", (e) => {
        if (pop.classList.contains("hidden")) return;
        const t = e.target;
        if (pop.contains(t) || btn.contains(t) || summaryBtn?.contains(t)) return;
        close();
    });

    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") close();
    });

    qFmt?.addEventListener("change", () => {
        if (app.elements.format) {
            app.elements.format.value = qFmt.value;
            app.elements.format.dispatchEvent(new Event("change", { bubbles: true }));
        }
    });

    qSr?.addEventListener("change", () => {
        if (app.elements.sampleRate) {
            app.elements.sampleRate.value = qSr.value;
            app.elements.sampleRate.dispatchEvent(new Event("change", { bubbles: true }));
        }
    });
}
