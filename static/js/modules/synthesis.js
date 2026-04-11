function parseFilenameFromDisposition(contentDisposition) {
    if (!contentDisposition) return "audio_file.mp3";
    const match = contentDisposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
    return match && match[1] ? match[1].replace(/['"]/g, "") : "audio_file.mp3";
}

function formatSize(bytes) {
    if (!bytes) return "-";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function parseBoolFlag(raw) {
    return String(raw || "").trim().toLowerCase() === "true";
}

/** Синхронно с app/constants.py и static/js/app.js (TEXT_MAX_LENGTH) */
const TEXT_MAX_LENGTH = 50_000;

export class SynthesisModule {
    constructor(options = {}) {
        this.api = options.api;
        this.state = options.state;
        this.elements = options.elements;
        this.notify = options.notify;
        this.reader = options.reader;
        this.resources = options.resources || {};
        this.onAudioReady = options.onAudioReady;
        this.onDone = options.onDone;
        this.onSynthesisMeta = options.onSynthesisMeta;
        /** Sprint S3.2 — единая валидация из PremiumApp */
        this.validateBeforeSynthesis = options.validateBeforeSynthesis;
        this.applyValidationFailure = options.applyValidationFailure;
        /** Sprint S3.3 — сброс isProcessing через приложение */
        this.onSetProcessing = options.onSetProcessing;
        this.onSynthesisTelemetryStart = options.onSynthesisTelemetryStart;
        /** Sprint P0.2 — показать блок «ожидание» у плеера до blob */
        this.onSynthAudioWaiting = options.onSynthAudioWaiting;
        /** Sprint P4.2 — расширенная обработка ошибок */
        this.onSynthesisErrorRecovery = options.onSynthesisErrorRecovery;
        /** Sprint S3 — частичный синтез (бейдж в UI), в т.ч. режим чтения */
        this.onPartialSynthesisUi = options.onPartialSynthesisUi;
        this.onSynthesisRealtimeProgress = options.onSynthesisRealtimeProgress;
        this.progressEventSource = null;
        this.activeRequestId = null;
        // Загрузка файла: см. PremiumApp.setupUploadHandlers() в app.js (единая точка)
    }

    buildRequestId() {
        if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
            return crypto.randomUUID();
        }
        return `req-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
    }

    closeProgressStream(resetRequestId = true) {
        if (this.progressEventSource) {
            this.progressEventSource.close();
            this.progressEventSource = null;
        }
        if (resetRequestId) {
            this.activeRequestId = null;
        }
    }

    _formatEta(sec) {
        if (sec <= 0) return "≈ 0 сек";
        if (sec < 60) return `≈ ${sec} сек`;
        const m = Math.floor(sec / 60);
        const s = sec % 60;
        return `≈ ${m}м ${s}с`;
    }

    applyRealtimeProgress(data = {}) {
        const percent = Math.max(0, Math.min(100, Number(data.progress) || 0));
        const elapsedSec = Math.max(0, Number(data.seconds_elapsed) || 0);
        const remainingSec = Math.max(0, Number(data.estimated_remaining) || 0);

        const fillEl = document.getElementById("progressFill");
        const textEl = document.getElementById("progressText");
        const etaEl = document.getElementById("estimatedTime");
        const chunkEl = this.elements.currentChunk;
        const totalEl = this.elements.totalChunks;

        if (fillEl) {
            fillEl.style.width = `${percent}%`;
            if (percent < 100) fillEl.classList.remove("progress-fill--error");
        }
        this.elements.progressPercent && (this.elements.progressPercent.textContent = `${Math.round(percent)}%`);

        const totalChunks = Number(data.total_chunks) || Number(totalEl?.textContent) || 1;
        const doneChunks = Math.min(totalChunks, Math.max(0, Number(data.chunk_done) || 0));
        if (chunkEl) chunkEl.textContent = String(doneChunks);
        if (totalEl) totalEl.textContent = String(totalChunks);

        if (textEl) {
            const label = `Синтез... ${Math.round(percent)}% • ${elapsedSec} сек • ~${remainingSec} сек осталось • ${doneChunks}/${totalChunks} фрагмент`;
            textEl.textContent = label;
        }

        if (etaEl) {
            etaEl.classList.remove("estimated-time--hidden");
            etaEl.textContent = `${this._formatEta(remainingSec)} · прошло ${elapsedSec} сек`;
        }

        this.onSynthesisRealtimeProgress?.({
            progress: percent,
            secondsElapsed: elapsedSec,
            estimatedRemaining: remainingSec,
            chunkDone: doneChunks,
            totalChunks,
        });
    }

    startProgressStream(requestId, totalChunks, retryAttempt = 0) {
        this.closeProgressStream();
        this.activeRequestId = requestId;
        const totalEl = this.elements.totalChunks;
        if (totalEl && totalChunks > 0) totalEl.textContent = String(totalChunks);

        if (typeof EventSource === "undefined") return;

        const src = new EventSource(`/synthesize_progress/${encodeURIComponent(requestId)}`);
        this.progressEventSource = src;

        const parsePayload = (event) => {
            try {
                return JSON.parse(event.data || "{}");
            } catch {
                return {};
            }
        };

        src.addEventListener("progress", (event) => {
            if (requestId !== this.activeRequestId) return;
            this.applyRealtimeProgress(parsePayload(event));
        });

        src.addEventListener("chunk_done", (event) => {
            if (requestId !== this.activeRequestId) return;
            const payload = parsePayload(event);
            if (payload.total_chunks && payload.chunk_done) {
                this.applyRealtimeProgress(payload);
            }
        });

        src.addEventListener("finished", (event) => {
            if (requestId !== this.activeRequestId) return;
            const payload = parsePayload(event);
            this.applyRealtimeProgress({ ...payload, progress: 100, estimated_remaining: 0 });
            this.closeProgressStream();
        });

        src.addEventListener("failed", (event) => {
            if (requestId !== this.activeRequestId) return;
            const payload = parsePayload(event);
            this.applyRealtimeProgress({ ...payload, progress: payload.progress || 100 });
            this.closeProgressStream();
        });

        src.onerror = () => {
            if (requestId !== this.activeRequestId) {
                this.closeProgressStream();
                return;
            }
            src.close();
            this.progressEventSource = null;

            if (retryAttempt >= 4) {
                this.closeProgressStream();
                return;
            }

            const retryDelayMs = 120 + retryAttempt * 120;
            setTimeout(() => {
                if (requestId !== this.activeRequestId) return;
                this.startProgressStream(requestId, totalChunks, retryAttempt + 1);
            }, retryDelayMs);
        };
    }

    humanReadableError(message) {
        if (message.includes("401") || message.includes("OAuth"))
            return "Ошибка авторизации Yandex: токен истёк. Перезапустите сервер.";
        if (message.includes("429"))
            return "Слишком много запросов. Подождите 10 секунд и повторите.";
        if (message.includes("voice") && message.includes("not found"))
            return "Выбранный голос не поддерживается. Попробуйте другой.";
        if (message.includes("Failed to fetch") || message.includes("NetworkError"))
            return "Нет соединения с сервером. Проверьте что сервер запущен.";
        if (message.includes("500"))
            return "Внутренняя ошибка сервера. Проверьте логи.";
        return message;
    }

    /**
     * Если PremiumApp не передал validateBeforeSynthesis (юнит-тесты, изолированный модуль),
     * используем тот же набор правил, что и PremiumApp.validateBeforeSynthesis (app.js).
     */
    _defaultValidateGate() {
        const errors = [];
        const text = (this.elements.text?.value || "").trim();
        if (!text) errors.push({ field: "text", message: "Введите текст для синтеза." });
        if (text.length > TEXT_MAX_LENGTH) {
            errors.push({
                field: "text",
                message: `Текст слишком длинный (макс. ${TEXT_MAX_LENGTH} символов).`,
            });
        }
        const mixedPayload = this.state.mixedLanguagePayload ?? this.state.mixedLanguageMode;
        if (mixedPayload && (!this.state.selectedVoiceRu || !this.state.selectedVoiceEn)) {
            errors.push({
                field: "voice",
                message: "Выберите голос для русского и для английского.",
            });
        }
        if (!mixedPayload && !this.state.selectedVoice) {
            errors.push({ field: "voice", message: "Выберите голос." });
        }
        if (typeof navigator !== "undefined" && !navigator.onLine) {
            errors.push({ field: "api", message: "Для синтеза нужно подключение к интернету." });
        }
        return { valid: errors.length === 0, errors };
    }

    async handleSubmit(event) {
        event.preventDefault();
        if (this.state.isProcessing) return;

        const gate =
            typeof this.validateBeforeSynthesis === "function"
                ? this.validateBeforeSynthesis()
                : this._defaultValidateGate();
        if (gate && gate.valid === false) {
            if (typeof this.applyValidationFailure === "function") {
                this.applyValidationFailure(gate);
            } else {
                const first = gate.errors?.[0];
                if (first) this.notify?.show(first.message, "error");
            }
            return;
        }

        const text = (this.elements.text?.value || "").trim();
        if (text) {
            this.onSynthesisTelemetryStart?.({ textLength: text.length });
        }
        const isLarge = text.length > 10000;
        const formData = this.buildFormData(text);
        const requestId = this.buildRequestId();
        formData.append("requestId", requestId);

        this.startProcessing();
        const chunkCount = Math.ceil(text.length / 4000) || 1;
        this.showProgress(chunkCount);
        this.startProgressStream(requestId, chunkCount);

        /** P0.1 — optimistic: через 0.5s поднять до 10%, если ещё ждём */
        let optimisticTimer = null;
        const clearOptimistic = () => {
            if (optimisticTimer) {
                clearTimeout(optimisticTimer);
                optimisticTimer = null;
            }
        };
        optimisticTimer = setTimeout(() => {
            if (this.state.isProcessing) {
                this.updateProgress(10, "Обрабатываю текст...", chunkCount);
            }
        }, 500);

        this.onSynthAudioWaiting?.();

        let progressHideDelay = 300;
        let autoHideProgress = true;

        try {
            if (this.state.readerModeActive) {
                this.updateProgress(50, "Режим чтения", chunkCount);
                await this.runReaderMode(formData);
                this.updateProgress(100, "Готово!", chunkCount);
                clearOptimistic();
                const fillEl = document.getElementById("progressFill");
                fillEl?.classList.add("progress-fill--done-pulse");
                setTimeout(() => fillEl?.classList.remove("progress-fill--done-pulse"), 600);
                progressHideDelay = 2000;
                return;
            }

            this.updateProgress(50, "Синтез в процессе...", chunkCount);
            const response = await this.api.synthesizePremium(formData, { signal: this.abortController().signal });
            clearOptimistic();
            this.updateProgress(90, "Формирование аудио...", chunkCount);
            const blob = await response.blob();
            const filename = parseFilenameFromDisposition(response.headers.get("content-disposition"));
            const encodedDisplayFilename = response.headers.get("x-display-filename") || "";
            let displayFilename = filename;
            if (encodedDisplayFilename) {
                try {
                    displayFilename = decodeURIComponent(encodedDisplayFilename);
                } catch {
                    displayFilename = encodedDisplayFilename;
                }
            }
            const outputType = response.headers.get("x-output-type") || "combined";
            const filesCount = Number.parseInt(response.headers.get("x-saved-files-count") || "1", 10);
            const isPartial = (response.headers.get("x-partial") || "false").toLowerCase() === "true";
            const ssmlEnabled = parseBoolFlag(response.headers.get("x-ssml-enabled"));
            const ssmlAuto = parseBoolFlag(response.headers.get("x-ssml-auto"));
            const encodedPartialMessage = response.headers.get("x-partial-message") || "";
            let partialMessage = "";
            if (encodedPartialMessage) {
                try {
                    partialMessage = decodeURIComponent(encodedPartialMessage);
                } catch {
                    partialMessage = encodedPartialMessage;
                }
            }

            const audioUrl = URL.createObjectURL(blob);
            this.resources.currentAudioUrl = audioUrl;
            this.resources.lastAudioBlob = blob;
            this.resources.lastAudioFilename = filename;
            this.onSynthesisMeta?.({ ssmlEnabled, ssmlAuto });
            this.onAudioReady?.({
                audioUrl,
                filename,
                displayFilename,
                fileSize: blob.size,
                blob,
                partial: isPartial,
                partialMessage,
                ssmlEnabled,
                ssmlAuto,
            });

            const details = outputType === "separate" && filesCount > 1
                ? `Создано файлов: ${filesCount} (${filesCount - 1} частей + 1 общий)`
                : `Файл: ${filename} (${formatSize(blob.size)})`;
            this.updateProgress(100, "Готово!", chunkCount);
            const fillElDone = document.getElementById("progressFill");
            fillElDone?.classList.add("progress-fill--done-pulse");
            setTimeout(() => fillElDone?.classList.remove("progress-fill--done-pulse"), 600);
            this.notify?.show(`✅ Синтез завершён. ${details}`, "success");
            progressHideDelay = 2000;
        } catch (error) {
            clearOptimistic();
            if (error.name !== "AbortError") {
                autoHideProgress = false;
            } else {
                progressHideDelay = 300;
            }
            const fillEl = document.getElementById("progressFill");
            const textEl = document.getElementById("progressText");
            const etaEl = document.getElementById("estimatedTime");
            const isAbort = error.name === "AbortError";
            if (fillEl) {
                fillEl.style.width = "100%";
                fillEl.classList.toggle("progress-fill--error", !isAbort);
            }
            if (textEl) {
                textEl.textContent = isAbort ? "Отменено" : "Ошибка";
            }
            if (etaEl) etaEl.textContent = "";
            if (this.onSynthesisErrorRecovery) {
                this.onSynthesisErrorRecovery(error, { isAbort });
            } else if (error.name === "AbortError") {
                this.notify?.show("Синтез отменён", "warning");
            } else {
                this.notify?.show(`❌ ${this.humanReadableError(error.message)}`, "error");
            }
        } finally {
            this.closeProgressStream();
            this.stopProcessing();
            if (autoHideProgress) {
                setTimeout(() => this.hideProgress(), progressHideDelay);
            }
            await this.onDone?.();
        }
    }

    abortController() {
        this.resources.currentController = new AbortController();
        return this.resources.currentController;
    }

    buildFormData(text) {
        const formData = new FormData();
        formData.append("text", text);

        const mixedPayload =
            this.state.mixedLanguagePayload ?? this.state.mixedLanguageMode;
        if (mixedPayload) {
            formData.append("voice", this.state.selectedVoiceRu);
            formData.append("voiceRu", this.state.selectedVoiceRu);
            formData.append("voiceEn", this.state.selectedVoiceEn);
            formData.append("language", "mixed");
            formData.append("primaryLanguage", this.state.currentLanguage);
        } else {
            formData.append("voice", this.state.selectedVoice);
            formData.append("language", this.state.currentLanguage);
        }

        formData.append("format", this.elements.format?.value || "mp3");
        formData.append("sampleRate", this.elements.sampleRate?.value || "48000");
        formData.append("speed", this.elements.speed?.value || "1.0");
        formData.append("emotion", this.elements.emotion?.value || "neutral");
        formData.append("style", this.elements.style?.value || "default");
        formData.append("useSsml", this.elements.useSsml?.checked ? "true" : "false");

        const outputType = document.querySelector('input[name="outputType"]:checked')?.value || "combined";
        formData.append("outputType", outputType);

        return formData;
    }

    async runReaderMode(formData) {
        if (!this.reader) {
            this.notify?.show("Режим чтения недоступен", "error");
            throw new Error("reader_unavailable");
        }
        const data = await this.api.synthesizeReader(formData, { signal: this.abortController().signal });

        this.onPartialSynthesisUi?.({
            active: Boolean(data.partial),
            message: String(data.partial_message || ""),
        });
        this.onSynthesisMeta?.({
            ssmlEnabled: Boolean(data.ssml_enabled),
            ssmlAuto: Boolean(data.ssml_auto),
        });
        if (data.warnings?.length) {
            console.warn("Synthesis warnings:", data.warnings);
        }

        this.reader.setupFromSynthesis(data);

        const segmentCount = data.segments?.length || 0;
        const wordCount = (data.segments || []).reduce((acc, item) => {
            const words = (item.text || "").trim().split(/\s+/).filter(Boolean);
            return acc + words.length;
        }, 0);

        this.notify?.show(`✅ Режим чтения: ${segmentCount} сегментов · ${wordCount} слов`, "success");
    }

    startProcessing() {
        this.onSetProcessing?.(true);
    }

    stopProcessing() {
        this.onSetProcessing?.(false);
    }

    showProgress(totalChunks) {
        if (!this.elements.progressSection) return;
        const fillEl = document.getElementById("progressFill");
        if (fillEl) {
            fillEl.classList.remove("progress-fill--error");
        }
        this.elements.progressSection.classList.remove("progress-section--fadeout");
        this.elements.progressSection.classList.remove("hidden");
        this.elements.totalChunks && (this.elements.totalChunks.textContent = String(totalChunks));
        this.elements.currentChunk && (this.elements.currentChunk.textContent = "0");
        this.elements.progressPercent && (this.elements.progressPercent.textContent = "5%");
        /** P0.1 — сразу 5% + «Подключаюсь к серверу...» */
        this.updateProgress(5, "Подключаюсь к серверу...", totalChunks);
    }

    /**
     * @param percent 0–100
     * @param text короткий этап (если totalChunks<=1 — показывается как есть)
     * @param totalChunks число фрагментов или уже переданный total из showProgress
     */
    updateProgress(percent, text = "", totalChunks = 1) {
        const fillEl = document.getElementById("progressFill");
        const textEl = document.getElementById("progressText");
        const etaEl = document.getElementById("estimatedTime");
        const chunkEl = this.elements.currentChunk;
        const totalEl = this.elements.totalChunks;

        const safePercent = Math.max(0, Math.min(100, Number(percent) || 0));
        const total = Number(totalEl?.textContent) || Number(totalChunks) || 1;
        const current = Math.min(total, Math.max(0, Math.round((safePercent / 100) * total)));

        if (fillEl) {
            fillEl.style.width = `${safePercent}%`;
            if (safePercent < 100) fillEl.classList.remove("progress-fill--error");
        }
        this.elements.progressPercent && (this.elements.progressPercent.textContent = `${Math.round(safePercent)}%`);

        if (textEl) {
            /* P0.1: при малых % показываем переданный текст (optimistic), не «0 / N» */
            if (total > 1 && safePercent < 100 && safePercent >= 15) {
                textEl.textContent = `Обработка ${current} / ${total} фрагментов`;
            } else if (safePercent >= 100) {
                textEl.textContent = "Готово!";
            } else {
                textEl.textContent = text || "";
            }
        }

        if (etaEl) {
            if (safePercent >= 100) {
                etaEl.textContent = "";
                etaEl.classList.add("estimated-time--hidden");
            } else {
                etaEl.classList.remove("estimated-time--hidden");
                const approxPerFragment = 2.5;
                const sec = Math.max(
                    1,
                    Math.ceil((1 - safePercent / 100) * total * approxPerFragment),
                );
                etaEl.textContent = `≈ ${sec} сек`;
            }
        }

        if (chunkEl && totalEl) {
            chunkEl.textContent = String(current);
        }
    }

    hideProgress() {
        const section = this.elements.progressSection;
        if (!section || section.classList.contains("hidden")) return;
        section.classList.add("progress-section--fadeout");
        setTimeout(() => {
            section.classList.add("hidden");
            section.classList.remove("progress-section--fadeout");
        }, 260);
    }
}

export default SynthesisModule;
