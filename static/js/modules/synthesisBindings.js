export function installSynthesisSubmitBindings(app) {
    app.elements.ttsForm?.addEventListener("submit", async (event) => {
        try {
            await app.synthesis?.handleSubmit(event);
        } catch (error) {
            app.onSynthesisError(error?.message || "Synthesis failed");
            app.clearSynthesisStarted();
            app.reportFrontendEvent({
                event: "synthesis_failed",
                severity: "error",
                data: {
                    message: error?.message || "Synthesis failed",
                    code: error?.code || null,
                },
            });
            throw error;
        }
    });

    app.elements.synthesisBtn?.addEventListener("click", (event) => {
        const btn = app.elements.synthesisBtn;
        if (!btn) return;

        if (app.state?.isProcessing || btn.dataset.clickLock === "1") {
            event.preventDefault();
            return;
        }

        btn.dataset.clickLock = "1";
        setTimeout(() => {
            if (btn) btn.dataset.clickLock = "0";
        }, 700);

        // For non-submit markup fallback only; submit buttons use native form submit.
        if (btn.type !== "submit") {
            event.preventDefault();
            app.elements.ttsForm?.requestSubmit();
        }
    });
}
