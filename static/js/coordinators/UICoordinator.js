/**
 * UICoordinator — управление UI логикой приложения
 * Отвечает за: boot progress, char count, preflight, notifications, health, dialogs
 */

export default class UICoordinator {
    constructor(options = {}) {
        this.stateManager = options.stateManager;
        this.notify = options.notify;
        this.elements = options.elements;
        this.resultCard = options.resultCard;
        this.preflight = options.preflight;
        this.api = options.api;
        this.reader = options.reader;
        this.frontendHealth = options.frontendHealth;
        this.app = options.app; // For fallback to app methods
    }

    /**
     * Boot Progress
     */
    updateBootProgress(step) {
        return this.app?.updateBootProgress?.(step);
    }

    hideBootProgress() {
        return this.app?.hideBootProgress?.();
    }

    /**
     * Char Count
     */
    updateCharCount() {
        return this.app?.updateCharCount?.();
    }

    /**
     * Preflight Panel
     */
    updatePreflightPanel() {
        return this.app?.updatePreflightPanel?.();
    }

    collectPreflightWarnings() {
        return this.app?.collectPreflightWarnings?.();
    }

    /**
     * Status & Notifications
     */
    setStatus(type, message) {
        return this.app?.setStatus?.(type, message);
    }

    /**
     * Result Card & Warnings
     */
    updateResultCard(payload) {
        return this.app?.updateResultCard?.(payload);
    }

    setResultRuntimeWarnings(warnings) {
        return this.app?.setResultRuntimeWarnings?.(warnings);
    }

    showAudioWaitingState() {
        return this.app?.showAudioWaitingState?.();
    }

    /**
     * Frontend Health
     */
    notifyFrontendHealth(kind, data) {
        return this.app?.notifyFrontendHealth?.(kind, data);
    }

    renderHealthIndicatorUI() {
        return this.app?.renderHealthIndicatorUI?.();
    }

    renderHealthDetails() {
        return this.app?.renderHealthDetails?.();
    }

    setupFrontendHealthIndicator() {
        return this.app?.setupFrontendHealthIndicator?.();
    }

    refreshFrontendStatus(options) {
        return this.app?.refreshFrontendStatus?.(options);
    }

    /**
     * UI Refresh & Sync
     */
    updateSynthesisHint() {
        return this.app?.updateSynthesisHint?.();
    }

    updateReaderEntryState() {
        return this.app?.updateReaderEntryState?.();
    }

    refreshPresetUI() {
        return this.app?.refreshPresetUI?.();
    }

    syncAdvancedSummaryFromControls() {
        return this.app?.syncAdvancedSummaryFromControls?.();
    }

    syncMixedLanguagePayloadFromText() {
        return this.app?.syncMixedLanguagePayloadFromText?.();
    }

    syncSynthesisMetaSummary() {
        return this.app?.syncSynthesisMetaSummary?.();
    }

    syncPillsFromControls() {
        return this.app?.syncPillsFromControls?.();
    }

    /**
     * Dialogs & Modals
     */
    setupConfirmModal() {
        return this.app?.setupConfirmModal?.();
    }

    openConfirmModal(opts) {
        return this.app?.openConfirmModal?.(opts);
    }

    closeConfirmModal(result) {
        return this.app?.closeConfirmModal?.(result);
    }

    /**
     * Audio & File Operations
     */
    playAudio(url, filename, fileSize) {
        return this.app?.playAudio?.(url, filename, fileSize);
    }

    shareCurrentAudio() {
        return this.app?.shareCurrentAudio?.();
    }

    deleteCurrentAudio() {
        return this.app?.deleteCurrentAudio?.();
    }

    /**
     * Setup & Initialization
     */
    setupUploadHandlers() {
        return this.app?.setupUploadHandlers?.();
    }

    initQuickSettingsPopoverInline() {
        return this.app?.initQuickSettingsPopoverInline?.();
    }

    initSprint4Features() {
        return this.app?.initSprint4Features?.();
    }

    setupCancelHandler() {
        return this.app?.setupCancelHandler?.();
    }

    dispose() {
        // Cleanup if needed
    }
}
