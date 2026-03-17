import api from "./modules/api.js";
import NotificationCenter from "./modules/notifications.js";
import VoicePresets from "./modules/presets.js";
import ReaderModule from "./modules/reader.js";
import HistoryModule from "./modules/history.js";
import SynthesisModule from "./modules/synthesis.js";

const fallbackVoices = {
    "ru-RU": [
        { id: "jane", name: "Джейн", emoji: "👩" },
        { id: "filipp", name: "Филипп", emoji: "👨" },
        { id: "ermil", name: "Ермил", emoji: "👨" },
    ],
    "en-US": [
        { id: "john", name: "John", emoji: "👨" },
    ],
};
let voices = { ...fallbackVoices };
const byId = (id) => document.getElementById(id);

class PremiumApp {
    constructor() {
        this.frontendHealth = {
            broken: false,
            errorCount: 0,
            lastError: null,
        };
        this.state = {
            currentLanguage: localStorage.getItem("pref_language") || "ru-RU",
            mixedLanguageMode: false,
            readerModeActive: false,
            selectedVoice: null,
            selectedVoiceRu: localStorage.getItem("pref_voice_ru") || "jane",
            selectedVoiceEn: localStorage.getItem("pref_voice_en") || "john",
            isProcessing: false,
            activePreset: "custom",
            isApplyingPreset: false,
        };
        this.resources = { readerPlayer: null, currentAudioUrl: null, currentController: null };
        this.elements = {
            // === Форма синтеза ===
            ttsForm: byId("ttsForm"),
            text: byId("text"),
            synthesisBtn: byId("synthesisBtn"),
            statusMessage: byId("statusMessage"),

            // === Управление языком и режимами ===
            mixToggle: byId("mixToggle"),
            readerModeToggle: byId("readerModeToggle"),
            processTextBtn: byId("processTextBtn"),
            languageOptions: Array.from(
                document.querySelectorAll(".language-option")
            ),

            // === Уведомления ===
            toastContainer: byId("toastContainer"),

            // === Выбор голосов ===
            singleVoiceSection: byId("singleVoiceSection"),
            dualVoiceSection: byId("dualVoiceSection"),
            voiceGrid: byId("voiceGrid"),
            voiceGridRu: byId("voiceGridRu"),
            voiceGridEn: byId("voiceGridEn"),

            // === Настройки синтеза ===
            qualityPreset: byId("qualityPreset"),
            format: byId("format"),
            sampleRate: byId("sampleRate"),
            speed: byId("speed"),
            emotion: byId("emotion"),
            style: byId("style"),
            useSsml: byId("useSsml"),

            // === Прогресс синтеза ===
            progressSection: byId("progressSection"),
            currentChunk: byId("currentChunk"),
            totalChunks: byId("totalChunks"),
            progressPercent: byId("progressPercent"),

            // === Reader mode ===
            readerPanel: byId("readerPanel"),
            readerPreview: byId("readerPreview"),
            readerPlayerContainer: byId("readerPlayerContainer"),
            readerStats: byId("readerStats"),

            // === История и статистика ===
            filesList: byId("filesList"),
            myHistoryList: byId("myHistoryList"),
            userStats: byId("userStats"),

            // === Плеер и результаты ===
            audioSection: byId("audioSection"),
            audioPlayer: byId("audioPlayer"),
            audioFileName: byId("audioFileName"),
            audioDownloadBtn: byId("audioDownloadBtn"),
        };

        this.notify = new NotificationCenter({ statusEl: this.elements.statusMessage, toastContainer: this.elements.toastContainer });
        this.reader = new ReaderModule({ state: this.state, elements: this.elements, notify: this.notify, resources: this.resources });
        this.presets = new VoicePresets({ state: this.state, elements: this.elements, notify: this.notify });
        this.history = new HistoryModule({ api, elements: this.elements, notify: this.notify, onPlayFile: (url, name) => this.playAudio(url, name) });
        this.synthesis = new SynthesisModule({ api, state: this.state, elements: this.elements, notify: this.notify, reader: this.reader, resources: this.resources, onAudioReady: (payload) => this.playAudio(payload.audioUrl, payload.filename, payload.fileSize), onDone: () => this.history.loadAll() });

        this.setupFrontendDiagnostics();
        this.bindEvents();
        this.loadVoices();
        this.history.bind();
        this.history.loadAll();
    }

    setupFrontendDiagnostics() {
        window.__frontendHealth = this.frontendHealth;
        this.logFrontend("info", "app_init", "Frontend diagnostics initialized", {
            href: window.location.href,
        });

        window.addEventListener("error", (event) => {
            this.markFrontendBroken(
                "fatal",
                "window_error",
                event?.message || "Unhandled window error",
                {
                    source: event?.filename,
                    line: event?.lineno,
                    col: event?.colno,
                }
            );
        });

        window.addEventListener("unhandledrejection", (event) => {
            const reason = event?.reason;
            const message = reason?.message || String(reason || "Unhandled promise rejection");
            this.markFrontendBroken("fatal", "unhandled_rejection", message);
        });
    }

    markFrontendBroken(level, event, message, details = null) {
        this.frontendHealth.broken = true;
        this.frontendHealth.errorCount += 1;
        this.frontendHealth.lastError = {
            event,
            message,
            ts: new Date().toISOString(),
        };
        window.__frontendBroken = true;
        this.logFrontend(level, event, message, details);
    }

    async logFrontend(level, event, message, details = null) {
        const payload = {
            level,
            event,
            message,
            details,
            url: window.location.href,
            ts: new Date().toISOString(),
        };

        const marker = `[FRONTEND/${String(level || "info").toUpperCase()}]`;
        if (level === "fatal" || level === "error") {
            console.error(marker, event, message, details || "");
        } else if (level === "warning") {
            console.warn(marker, event, message, details || "");
        } else {
            console.info(marker, event, message, details || "");
        }

        try {
            await api.logFrontend(payload);
        } catch (error) {
            console.warn("[FRONTEND/WARN] failed to send frontend log", error?.message || error);
        }
    }

    async loadVoices() {
        try {
            const payload = await api.getVoices();
            const definitions = payload?.voices || {};
            voices = {
                "ru-RU": (definitions["ru-RU"]?.voices || fallbackVoices["ru-RU"])
                    .map((voice) => ({
                        id: voice.id,
                        name: voice.name || voice.id,
                        emoji: voice.gender === "male" ? "👨" : "👩",
                    })),
                "en-US": (definitions["en-US"]?.voices || fallbackVoices["en-US"])
                    .map((voice) => ({
                        id: voice.id,
                        name: voice.name || voice.id,
                        emoji: voice.gender === "male" ? "👨" : "👩",
                    })),
            };
            this.logFrontend("info", "voices_loaded", "Voice definitions loaded", {
                ruCount: voices["ru-RU"]?.length || 0,
                enCount: voices["en-US"]?.length || 0,
            });
        } catch {
            voices = { ...fallbackVoices };
            this.logFrontend("warning", "voices_fallback", "Using fallback voices due to /voices error");
        }

        this.ensureValidVoiceSelection();
        this.renderVoices();
    }

    ensureValidVoiceSelection() {
        const ruVoices = voices["ru-RU"] || [];
        const enVoices = voices["en-US"] || [];
        const currentVoices = voices[this.state.currentLanguage] || [];

        if (!ruVoices.some((voice) => voice.id === this.state.selectedVoiceRu)) {
            this.state.selectedVoiceRu = ruVoices[0]?.id || null;
        }
        if (!enVoices.some((voice) => voice.id === this.state.selectedVoiceEn)) {
            this.state.selectedVoiceEn = enVoices[0]?.id || null;
        }
        if (!currentVoices.some((voice) => voice.id === this.state.selectedVoice)) {
            this.state.selectedVoice = currentVoices[0]?.id || null;
        }
    }

    bindEvents() {
        this.elements.ttsForm?.addEventListener("submit", (event) => this.synthesis.handleSubmit(event));
        this.elements.mixToggle?.addEventListener("click", () => this.toggleMixedMode());
        this.elements.readerModeToggle?.addEventListener("click", () => this.reader.toggle());
        this.elements.processTextBtn?.addEventListener("click", () => this.reader.processPlainTextToReader());
        this.elements.languageOptions?.forEach((button) => {
            button.addEventListener("click", () => this.setLanguage(button.dataset.lang));
        });
        this.elements.qualityPreset?.addEventListener("change", (event) => this.presets.apply(event.target.value));
        [this.elements.format, this.elements.sampleRate, this.elements.speed, this.elements.emotion, this.elements.style, this.elements.useSsml].forEach((el) => el?.addEventListener(el.tagName === "INPUT" ? "input" : "change", () => this.presets.markCustom()));
        this.elements.text?.addEventListener("input", () => this.reader.updatePreview());
    }

    setLanguage(language) {
        if (!voices[language] || this.state.currentLanguage === language) return;
        this.state.currentLanguage = language;

        const currentLanguageVoices = voices[language] || [];
        const selectedIsValid = currentLanguageVoices.some((voice) => voice.id === this.state.selectedVoice);
        if (!selectedIsValid) this.state.selectedVoice = currentLanguageVoices[0]?.id || null;

        this.elements.languageOptions?.forEach((button) => {
            const isActive = button.dataset.lang === language;
            button.classList.toggle("active", isActive);
            button.setAttribute("aria-pressed", isActive ? "true" : "false");
        });

        this.renderVoices();

        const enNotice = document.getElementById("enVoiceNotice");
        if (enNotice) enNotice.classList.toggle("hidden", language !== "en-US");

        localStorage.setItem("pref_language", language);

        const badge = document.getElementById("activeLangBadge");
        if (badge) {
            badge.textContent = language === "ru-RU" ? "🇷🇺 Русский" : "🇺🇸 English";
        }
    }

    renderVoices() {
        this.ensureValidVoiceSelection();
        this.renderVoiceGrid(this.elements.voiceGrid, voices[this.state.currentLanguage], (id) => this.selectVoice(id), this.state.selectedVoice);
        this.renderVoiceGrid(this.elements.voiceGridRu, voices["ru-RU"], (id) => this.selectVoiceRu(id), this.state.selectedVoiceRu);
        this.renderVoiceGrid(this.elements.voiceGridEn, voices["en-US"], (id) => this.selectVoiceEn(id), this.state.selectedVoiceEn);
        if (!this.state.selectedVoice) this.selectVoice((voices[this.state.currentLanguage] || [])[0]?.id || null);
    }

    renderVoiceGrid(container, list = [], onSelect, selectedId) {
        if (!container) return;
        if (list.length === 0) {
            container.innerHTML = Array(3).fill(`
        <div class="voice-card skeleton animate-pulse">
            <div class="voice-avatar bg-slate-700 rounded-full w-10 h-10"></div>
            <div class="voice-name bg-slate-700 rounded w-16 h-3 mt-2"></div>
        </div>`).join("");
            return;
        }
        container.innerHTML = "";

        list.forEach((v) => {
            const card = document.createElement("div");
            card.className = `voice-card ${selectedId === v.id ? "selected" : ""}`;
            card.dataset.voice = v.id;

            const avatarEl = document.createElement("div");
            avatarEl.className = "voice-avatar";
            avatarEl.textContent = v.emoji;

            const nameEl = document.createElement("div");
            nameEl.className = "voice-name";
            nameEl.textContent = v.name;

            const previewBtn = document.createElement("button");
            previewBtn.className = "voice-preview-btn";
            previewBtn.type = "button";
            previewBtn.dataset.preview = v.id;
            previewBtn.innerHTML = '<i class="fas fa-play"></i>';

            card.appendChild(avatarEl);
            card.appendChild(nameEl);
            card.appendChild(previewBtn);

            card.addEventListener("click", () => onSelect(card.dataset.voice));
            previewBtn.addEventListener("click", (event) => {
                event.stopPropagation();
                this.playVoicePreview(previewBtn.dataset.preview, this.resolvePreviewLanguage(container));
            });

            container.appendChild(card);
        });
    }

    resolvePreviewLanguage(container) { if (container === this.elements.voiceGridEn) return "en-US"; return "ru-RU"; }
    selectVoice(id) { this.state.selectedVoice = id; this.renderVoices(); }
    selectVoiceRu(id) { this.state.selectedVoiceRu = id; localStorage.setItem("pref_voice_ru", id); this.renderVoices(); }
    selectVoiceEn(id) { this.state.selectedVoiceEn = id; localStorage.setItem("pref_voice_en", id); this.renderVoices(); }

    toggleMixedMode() {
        this.state.mixedLanguageMode = !this.state.mixedLanguageMode;
        this.elements.singleVoiceSection?.classList.toggle("hidden", this.state.mixedLanguageMode);
        this.elements.dualVoiceSection?.classList.toggle("hidden", !this.state.mixedLanguageMode);
        this.notify.show(this.state.mixedLanguageMode ? "🌐 Mixed mode enabled" : "Single language mode enabled", "info");
    }

    async playVoicePreview(voiceId, language) {
        try {
            const response = await api.getVoicePreview(voiceId, language);
            const audioUrl = URL.createObjectURL(await response.blob());
            const audio = new Audio(audioUrl);
            audio.onended = () => URL.revokeObjectURL(audioUrl);
            await audio.play();
        } catch (error) {
            this.logFrontend("error", "preview_error", error?.message || "Voice preview failed", {
                voiceId,
                language,
            });
            this.notify.show(`Preview error: ${error.message}`, "warning");
        }
    }

    playAudio(url, filename = "audio_file", fileSize = null) {
        if (!this.elements.audioPlayer || !this.elements.audioSection) return;
        this.elements.audioPlayer.src = url;
        this.elements.audioPlayer.load();
        this.elements.audioFileName && (this.elements.audioFileName.textContent = filename);
        this.elements.audioDownloadBtn && (this.elements.audioDownloadBtn.href = url);
        this.elements.audioSection.classList.remove("hidden");
        this.elements.audioSection.classList.add("block");
        if (fileSize && byId("audioFileSize")) byId("audioFileSize").textContent = `${Math.round(fileSize / 1024)} KB`;
        this.elements.audioPlayer.play().catch(() => null);
    }

    cleanupFiles(days) { return this.history.cleanupFiles(days); }
    deleteAllFiles() { return this.history.deleteAllFiles(); }
    processPlainTextToReader() { return this.reader.processPlainTextToReader(); }
}

window.app = new PremiumApp();
