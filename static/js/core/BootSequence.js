export const BOOT_SEQUENCE_STEPS = ["health", "voices", "files", "history", "ready"];

export class BootSequence {
    constructor(options = {}) {
        this.api = options.api;
    }

    async run(app) {
        if (!app) return;
        const silentRequest = { silent: true };
        const setStep = (step) => {
            if (typeof app.updateBootProgress === "function") {
                app.updateBootProgress(step === "history" ? "files" : step);
            }
        };

        setStep("health");
        await app.pingApiHealth({ silent: true, skipStatus: true });

        setStep("voices");
        await app.loadVoices({ silent: true });

        setStep("files");
        await this.api.getFiles(silentRequest).catch(() => []);

        setStep("history");
        await this.api.getHistory(silentRequest).catch(() => ({ files: [] }));
        await app.history?.loadAll();

        await app.refreshFrontendStatus({ silent: true });

        setStep("ready");
        if (!app.state?.isProcessing) {
            app.setStatus("idle", "Готово к синтезу");
        }
    }
}

export default BootSequence;