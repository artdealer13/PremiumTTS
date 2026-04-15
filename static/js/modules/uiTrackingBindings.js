export function installUiTrackingBindings(app) {
    document.addEventListener("click", (e) => {
        const btn = e.target.closest?.("button, [role='button']");
        if (!btn) return;

        const isDisabled = btn.disabled || btn.classList.contains("disabled") ||
            btn.getAttribute("aria-disabled") === "true";

        const onclick = btn.getAttribute("onclick") || "";
        const canBeBlocked =
            btn.id === "synthesisBtn"
            || onclick.includes("deleteAllFiles")
            || onclick.includes("cleanupFiles")
            || btn.dataset.action === "delete-all"
            || btn.dataset.action === "cleanup";

        if (isDisabled && canBeBlocked) {
            const eventPayload = {
                event: "click_disabled_button",
                severity: "warn",
                data: {
                    id: btn.id || null,
                    text: btn.textContent?.trim().slice(0, 40) || null,
                    classes: btn.className || null,
                },
            };
            window.app?.reportFrontendEvent?.({
                ...eventPayload,
            });
        }
    }, { capture: true });

    document.addEventListener("click", (e) => {
        const btn = app.elements.synthesisBtn;
        if (!btn || !btn.disabled) return;
        const r = btn.getBoundingClientRect();
        if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) return;
        const now = Date.now();
        if (now - app._lastDisabledSynthToastAt < 2000) return;
        app._lastDisabledSynthToastAt = now;
        btn.classList.add("synthesis-btn--shake");
        setTimeout(() => btn.classList.remove("synthesis-btn--shake"), 300);

        const text = (app.elements.text?.value || "").trim();
        const len = (app.elements.text?.value || "").length;
        let msg = "Действие недоступно";
        if (app.state.isProcessing) {
            msg = "Синтез уже выполняется, дождитесь завершения";
        } else if (!text) {
            msg = "Введите текст или загрузите файл";
        } else if (len > 50_000) {
            msg = "Текст превышает лимит в 50000 символов";
        } else if (app.state.mixedLanguagePayload && (!app.state.selectedVoiceRu || !app.state.selectedVoiceEn)) {
            msg = "Выберите голос для синтеза";
        } else if (!app.state.mixedLanguagePayload && !app.state.selectedVoice) {
            msg = "Выберите голос для синтеза";
        }
        app.notify?.show(msg, "warning");
    }, true);

    const clickLog = [];
    document.addEventListener("click", (e) => {
        const now = Date.now();
        const el = e.target.closest("button, [data-action]");
        if (!el) return;

        clickLog.push({ el, ts: now });
        const recent = clickLog.filter((x) => x.el === el && now - x.ts < 1000);
        if (recent.length >= 3) {
            const rageKey = [el.id || "", el.className || "", el.textContent?.trim().slice(0, 40) || ""].join("|");
            const lastTs = app._lastRageClickByElement.get(rageKey) || 0;
            if (now - lastTs < 3000) {
                clickLog.length = 0;
                return;
            }
            app._lastRageClickByElement.set(rageKey, now);
            window.app?.reportFrontendEvent?.({
                event: "rage_click",
                source: "browser",
                severity: "warn",
                data: {
                    id: el.id || null,
                    text: el.textContent?.trim().slice(0, 40) || null,
                    classes: el.className || null,
                },
            });
            clickLog.length = 0;
        }
    }, { capture: true });
}
