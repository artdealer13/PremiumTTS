import AudioPlayer from "./audioPlayer.js";

export function getResultCardLanguageLabel(state) {
    if (state.mixedLanguagePayload) return "Mixed (RU+EN)";
    return state.currentLanguage === "en-US" ? "English" : "Русский";
}

export function getResultCardVoiceLabel(state) {
    if (state.mixedLanguagePayload) {
        const ru = state.selectedVoiceRu || "—";
        const en = state.selectedVoiceEn || "—";
        return `${ru} + ${en}`;
    }
    return state.selectedVoice || state.selectedVoiceRu || "—";
}

export function updateResultCard(elements, state, { status = "idle", message = "" } = {}) {
    const statusEl = elements.resultCardStatus;
    const dotEl = elements.resultStatusDot;
    const voiceEl = elements.resultCardVoice;
    const langEl = elements.resultCardLanguage;
    const formatEl = elements.resultCardFormat;
    const messageEl = elements.resultCardMessage;
    const statusMap = {
        idle: "Ожидание",
        processing: "Синтез",
        success: "Готово",
        partial: "Частично",
        error: "Ошибка",
    };
    if (!statusEl || !voiceEl || !langEl || !formatEl || !messageEl) return;

    statusEl.classList.remove(
        "synthesis-result-card__status--idle",
        "synthesis-result-card__status--processing",
        "synthesis-result-card__status--success",
        "synthesis-result-card__status--partial",
        "synthesis-result-card__status--error",
    );
    statusEl.classList.add(`synthesis-result-card__status--${status}`);
    statusEl.textContent = statusMap[status] || status;

    if (dotEl) {
        dotEl.classList.remove(
            "synthesis-result-card__dot--idle",
            "synthesis-result-card__dot--processing",
            "synthesis-result-card__dot--success",
            "synthesis-result-card__dot--partial",
            "synthesis-result-card__dot--error",
        );
        dotEl.classList.add(`synthesis-result-card__dot--${status}`);
    }

    voiceEl.textContent = getResultCardVoiceLabel(state);
    langEl.textContent = getResultCardLanguageLabel(state);
    formatEl.textContent = (elements.format?.value || "mp3").toUpperCase();
    messageEl.textContent = message || "Ожидание синтеза";
}

/**
 * Factory function to create result card manager
 * @param {Object} app - PremiumApp instance with state, elements, resources, notify, history
 * @param {Object} api - API client for file deletion
 * @param {Function} openConfirmModal - Modal confirmation function
 * @returns {Object} Result card API
 */
export function createResultCardManager(app, api, openConfirmModal) {
    let resultPlayer = null;

    const destroyResultPlayer = () => {
        if (resultPlayer) {
            resultPlayer.destroy();
            resultPlayer = null;
        }
    };

    const updateRealtimeProgressCard = ({
        progress = 0,
        secondsElapsed = 0,
        estimatedRemaining = 0,
        chunkDone = 0,
        totalChunks = 0,
    } = {}) => {
        const safeProgress = Math.max(0, Math.min(100, Number(progress) || 0));
        const fragments = totalChunks > 0 ? `${chunkDone}/${totalChunks}` : "0/1";
        const message = `Синтез... ${Math.round(safeProgress)}% • прошло ${secondsElapsed} сек • ~${estimatedRemaining} сек осталось • ${fragments} фрагмент`;
        updateResultCard(app.elements, app.state, {
            status: safeProgress >= 100 ? "success" : "processing",
            message,
        });
    };

    const setResultRuntimeWarnings = (warnings = []) => {
        app.state.resultCardWarnings.runtime = (warnings || []).filter(Boolean);
        renderResultCardWarnings();
    };

    const renderResultCardWarnings = () => {
        const wrap = app.elements.resultCardWarnings;
        const list = app.elements.resultCardWarningsList;
        if (!wrap || !list) return;

        const merged = Array.from(
            new Set(
                [
                    ...(app.state.resultCardWarnings.preflight || []),
                    ...(app.state.resultCardWarnings.runtime || []),
                ].filter(Boolean)
            )
        );

        if (!merged.length) {
            wrap.classList.add("hidden");
            wrap.setAttribute("hidden", "");
            list.innerHTML = "";
            return;
        }

        list.innerHTML = "";
        const fragment = document.createDocumentFragment();
        merged.forEach((msg) => {
            const item = document.createElement("li");
            item.textContent = msg;
            fragment.appendChild(item);
        });
        list.appendChild(fragment);
        wrap.classList.remove("hidden");
        wrap.removeAttribute("hidden");
    };

    const playAudio = (url, filename = "audio_file", fileSize = null) => {
        document.getElementById("audioWaitingBlock")?.classList.add("hidden");
        if (app.elements.audioPlayer) app.elements.audioPlayer.classList.add("hidden");
        app.elements.audioSection?.classList.remove("audio-section--waiting");
        app.elements.resultWaveform?.classList.remove("result-waveform--waiting");
        if (!app.elements.audioPlayer || !app.elements.audioSection) return;

        if (
            app.resources.currentAudioUrl &&
            app.resources.currentAudioUrl !== url &&
            app.resources.currentAudioUrl.startsWith("blob:")
        ) {
            URL.revokeObjectURL(app.resources.currentAudioUrl);
        }

        app.elements.audioFileName &&
            (app.elements.audioFileName.textContent = filename);
        app.elements.audioDownloadBtn &&
            (app.elements.audioDownloadBtn.href = url);
        app.elements.audioSection.classList.remove("hidden");
        app.elements.audioSection.classList.add("block");
        app.elements.audioSection.classList.remove("audio-reveal");
        void app.elements.audioSection.offsetWidth;
        app.elements.audioSection.classList.add("audio-reveal");
        if (fileSize && app.elements.audioFileSize) {
            app.elements.audioFileSize.textContent = `${Math.round(fileSize / 1024)} KB`;
        }
        if (app.elements.resultTextPreview) {
            const raw = (app.elements.text?.value || "").trim();
            app.elements.resultTextPreview.textContent = raw
                ? `${raw.slice(0, 160)}${raw.length > 160 ? "..." : ""}`
                : "Текст не найден";
        }
        app.resources.currentAudioUrl = url;

        destroyResultPlayer();
        if (app.elements.resultWaveform instanceof HTMLElement) {
            resultPlayer = new AudioPlayer({
                root: app.elements.resultWaveform,
                audio: app.elements.audioPlayer,
                src: url,
                autoplay: true,
                playbackRates: [0.8, 1.0, 1.2],
                onError: () => {
                    app.notify?.show("Ошибка воспроизведения. Повторная попытка...", "warning");
                },
            });
        }

        const meta = app.state.lastSynthesisMeta || { ssmlEnabled: false, ssmlAuto: false };
        const ssmlHint = meta.ssmlAuto
            ? " · Улучшенная просодия (auto SSML)"
            : meta.ssmlEnabled
                ? " · Улучшенная просодия (SSML)"
                : "";
        updateResultCard(app.elements, app.state, {
            status: "success",
            message: `Файл готов: ${filename}${ssmlHint}`,
        });
    };

    const deleteCurrentAudio = async () => {
        if (!app.resources.currentAudioUrl && !app.resources.lastAudioFilename) {
            app.notify?.show("Нет аудио для удаления", "info");
            return;
        }

        const deletedFilename = app.resources.lastAudioFilename;

        const confirmed = await openConfirmModal?.({
            title: "Удалить текущее аудио?",
            message: "Карточка результата будет очищена.",
            confirmText: "Удалить",
        });
        if (!confirmed) return;

        if (deletedFilename) {
            try {
                await api.delete(deletedFilename);
            } catch {
                /* file may already be deleted, keep UI cleanup */
            }
        }

        if (app.resources.currentAudioUrl?.startsWith("blob:")) {
            URL.revokeObjectURL(app.resources.currentAudioUrl);
        }

        app.resources.currentAudioUrl = null;
        app.resources.lastAudioBlob = null;
        app.resources.lastAudioFilename = null;

        destroyResultPlayer();

        if (app.elements.audioPlayer) {
            app.elements.audioPlayer.pause();
            app.elements.audioPlayer.removeAttribute("src");
            app.elements.audioPlayer.load();
            app.elements.audioPlayer.classList.add("hidden");
        }

        app.elements.audioSection?.classList.add("hidden");
        app.elements.audioFileName &&
            (app.elements.audioFileName.textContent = "audio.mp3");
        app.elements.audioFileSize &&
            (app.elements.audioFileSize.textContent = "0 KB");
        app.elements.resultTextPreview &&
            (app.elements.resultTextPreview.textContent =
                "Текст превью появится после синтеза");
        updateResultCard(app.elements, app.state, { status: "idle", message: "Ожидание синтеза" });
        app.notify?.show("Текущее аудио удалено", "success");

        const currentFiles = app.stateManager?.get("files");
        if (deletedFilename && Array.isArray(currentFiles)) {
            const nextFiles = currentFiles.filter((item) => item?.name !== deletedFilename);
            app.stateManager.set("files", nextFiles);
        } else {
            app.history?.loadAll?.();
        }
    };

    const updatePartialSynthesisBadge = (active, message = "") => {
        const wrap = document.getElementById("partialSynthesisBadge");
        const details = document.getElementById("partialSynthesisDetails");
        const detailsText = document.getElementById("partialSynthesisDetailsText");
        const toggle = document.getElementById("partialSynthesisDetailsToggle");
        if (!wrap) return;

        if (!active) {
            setResultRuntimeWarnings([]);
            wrap.classList.add("hidden");
            wrap.setAttribute("hidden", "");
            details?.classList.add("hidden");
            details?.setAttribute("hidden", "");
            toggle?.classList.add("hidden");
            toggle?.setAttribute("hidden", "");
            toggle?.setAttribute("aria-expanded", "false");
            if (detailsText) detailsText.textContent = "";
            return;
        }

        wrap.classList.remove("hidden");
        wrap.removeAttribute("hidden");
        setResultRuntimeWarnings([message || "Синтез частично завершён, проверьте детали."]);
        updateResultCard(app.elements, app.state, {
            status: "partial",
            message: message || "Синтез частично завершён, проверьте детали.",
        });
        const detailMsg = (message || "").trim();
        if (detailsText) {
            detailsText.textContent =
                detailMsg || "Сервер сообщил о частичном синтезе без деталей.";
        }
        if (toggle && details) {
            if (detailMsg) {
                toggle.classList.remove("hidden");
                toggle.removeAttribute("hidden");
            } else {
                toggle.classList.add("hidden");
                toggle.setAttribute("hidden", "");
            }
            details.classList.add("hidden");
            details.setAttribute("hidden", "");
            toggle.setAttribute("aria-expanded", "false");
        }
    };

    const setupPartialSynthesisBadgeToggle = () => {
        document
            .getElementById("partialSynthesisDetailsToggle")
            ?.addEventListener("click", (e) => {
                e.preventDefault();
                const details = document.getElementById("partialSynthesisDetails");
                const toggle = document.getElementById("partialSynthesisDetailsToggle");
                if (!details || !toggle || toggle.classList.contains("hidden")) return;
                const isOpen = !details.classList.contains("hidden");
                if (isOpen) {
                    details.classList.add("hidden");
                    details.setAttribute("hidden", "");
                    toggle.setAttribute("aria-expanded", "false");
                } else {
                    details.classList.remove("hidden");
                    details.removeAttribute("hidden");
                    toggle.setAttribute("aria-expanded", "true");
                }
            });
    };

    const updateResultCardMethod = ({ status = "idle", message = "" } = {}) => {
        return updateResultCard(app.elements, app.state, { status, message });
    };

    return {
        updateRealtimeProgressCard,
        setResultRuntimeWarnings,
        renderResultCardWarnings,
        playAudio,
        deleteCurrentAudio,
        updatePartialSynthesisBadge,
        setupPartialSynthesisBadgeToggle,
        updateResultCard: updateResultCardMethod,
    };
}
