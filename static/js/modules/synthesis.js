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
        this.setupFileUpload();
    }

    setupFileUpload() {
        const fileInput = document.getElementById("textFile");
        const uploadBtn = document.getElementById("uploadBtn");
        const statusEl = document.getElementById("fileUploadStatus");
        if (!fileInput || !uploadBtn) return;

        uploadBtn.addEventListener("click", () => fileInput.click());

        fileInput.addEventListener("change", async (event) => {
            const file = event.target?.files?.[0];
            if (!file) return;

            try {
                const text = await file.text();
                if (this.elements.text) this.elements.text.value = text;
                statusEl && (statusEl.textContent = `Файл: ${file.name}`);
                this.notify?.show(`Файл загружен: ${file.name}`, "success");
            } catch {
                statusEl && (statusEl.textContent = `Ошибка чтения: ${file.name}`);
                this.notify?.show("Не удалось прочитать файл", "error");
            } finally {
                fileInput.value = "";
            }
        });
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

    async handleSubmit(event) {
        event.preventDefault();
        if (this.state.isProcessing) return;
        console.log("[synthesis] start triggered");

        const validationError = this.validateInput();
        if (validationError) {
            this.notify?.show(validationError, "error");
            return;
        }

        const text = (this.elements.text?.value || "").trim();
        const isLarge = text.length > 10000;
        const formData = this.buildFormData(text);

        this.startProcessing();
        this.showProgress(Math.ceil(text.length / 4000) || 1);
        this.updateProgress(5, "Подготовка запроса...", "Оценка времени...");

        try {
            if (this.state.readerModeActive) {
                this.updateProgress(50, "Обработка в режиме чтения...", "Почти готово");
                await this.runReaderMode(formData);
                this.updateProgress(100, "Готово", "0 сек");
                return;
            }

            this.updateProgress(50, "Синтез в процессе...", isLarge ? "Это может занять время" : "Почти готово");
            const response = await this.api.synthesizePremium(formData, { signal: this.abortController().signal });
            this.updateProgress(90, "Формирование аудио...", "Завершение...");
            const blob = await response.blob();
            const filename = parseFilenameFromDisposition(response.headers.get("content-disposition"));
            const outputType = response.headers.get("x-output-type") || "combined";
            const filesCount = Number.parseInt(response.headers.get("x-saved-files-count") || "1", 10);
            const isPartial = (response.headers.get("x-partial") || "false").toLowerCase() === "true";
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
            this.onAudioReady?.({ audioUrl, filename, fileSize: blob.size });

            if (isPartial) {
                const warningText = partialMessage
                    ? `Предупреждение: часть текста не была синтезирована (${partialMessage})`
                    : "Предупреждение: часть текста не была синтезирована";
                this.notify?.show(warningText, "warning");
            }

            const details = outputType === "separate" && filesCount > 1
                ? `Создано файлов: ${filesCount} (${filesCount - 1} частей + 1 общий)`
                : `Файл: ${filename} (${formatSize(blob.size)})`;
            this.updateProgress(100, "Готово", "0 сек");
            this.notify?.show(`✅ Синтез завершён. ${details}`, "success");
        } catch (error) {
            if (error.name === "AbortError") {
                this.notify?.show("Синтез отменён", "warning");
            } else {
                this.notify?.show(`❌ ${this.humanReadableError(error.message)}`, "error");
            }
        } finally {
            this.stopProcessing();
            setTimeout(() => this.hideProgress(), 300);
            await this.onDone?.();
        }
    }

    abortController() {
        this.resources.currentController = new AbortController();
        return this.resources.currentController;
    }

    validateInput() {
        const text = (this.elements.text?.value || "").trim();
        if (!text) return "Введите текст для синтеза.";
        if (text.length > 50000) return "Текст слишком длинный (макс. 50 000 символов).";

        if (this.state.mixedLanguageMode && (!this.state.selectedVoiceRu || !this.state.selectedVoiceEn)) {
            return "Выберите голос для русского и для английского.";
        }

        if (!this.state.mixedLanguageMode && !this.state.selectedVoice) {
            return "Выберите голос.";
        }

        return null;
    }

    buildFormData(text) {
        const formData = new FormData();
        formData.append("text", text);

        if (this.state.mixedLanguageMode) {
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
        const data = await this.api.synthesizeReader(formData, { signal: this.abortController().signal });

        if (data.partial) {
            this.notify?.show(
                "⚠️ Синтез выполнен частично — часть текста могла быть пропущена.",
                "warning"
            );
        }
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
        this.state.isProcessing = true;
        if (!this.elements.synthesisBtn) return;
        this.elements.synthesisBtn.disabled = true;
        this.elements.synthesisBtn.classList.add("processing");
    }

    stopProcessing() {
        this.state.isProcessing = false;
        if (!this.elements.synthesisBtn) return;
        this.elements.synthesisBtn.disabled = false;
        this.elements.synthesisBtn.classList.remove("processing");
    }

    showProgress(totalChunks) {
        if (!this.elements.progressSection) return;
        this.elements.progressSection.classList.remove("hidden");
        this.elements.totalChunks && (this.elements.totalChunks.textContent = String(totalChunks));
        this.elements.currentChunk && (this.elements.currentChunk.textContent = "0");
        this.elements.progressPercent && (this.elements.progressPercent.textContent = "0%");
        this.updateProgress(0, "Подготовка фрагментов...", "Оценка времени...");
    }

    updateProgress(percent, text = "", estimated = "") {
        const fillEl = document.getElementById("progressFill");
        const textEl = document.getElementById("progressText");
        const etaEl = document.getElementById("estimatedTime");
        const chunkEl = this.elements.currentChunk;
        const totalEl = this.elements.totalChunks;

        const safePercent = Math.max(0, Math.min(100, Number(percent) || 0));
        fillEl && (fillEl.style.width = `${safePercent}%`);
        this.elements.progressPercent && (this.elements.progressPercent.textContent = `${Math.round(safePercent)}%`);
        if (textEl && text) textEl.textContent = text;
        if (etaEl && estimated) etaEl.textContent = estimated;
        if (chunkEl && totalEl) {
            const total = Number(totalEl.textContent) || 1;
            const current = Math.min(total, Math.max(0, Math.round((safePercent / 100) * total)));
            chunkEl.textContent = String(current);
        }
    }

    hideProgress() {
        this.elements.progressSection?.classList.add("hidden");
    }
}

export default SynthesisModule;
