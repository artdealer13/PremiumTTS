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

    app.elements.synthesisBtn?.addEventListener("click", () => {
        // Keep explicit click binding in case button type/markup changes.
        app.elements.ttsForm?.requestSubmit();
    });
}
