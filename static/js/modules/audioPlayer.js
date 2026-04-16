function formatTime(seconds) {
    const total = Math.max(0, Math.floor(Number(seconds) || 0));
    const mins = Math.floor(total / 60);
    const secs = total % 60;
    return `${mins}:${String(secs).padStart(2, "0")}`;
}

function hashSeed(text) {
    let h = 2166136261;
    const str = String(text || "audio");
    for (let i = 0; i < str.length; i += 1) {
        h ^= str.charCodeAt(i);
        h = Math.imul(h, 16777619);
    }
    return Math.abs(h >>> 0) || 1;
}

function createBars(seed, count = 84) {
    const bars = [];
    let state = seed;
    for (let i = 0; i < count; i += 1) {
        state ^= state << 13;
        state ^= state >>> 17;
        state ^= state << 5;
        const n = Math.abs(state % 1000) / 1000;
        bars.push(0.18 + n * 0.76);
    }
    return bars;
}

function safeMediaCall(fn) {
    try {
        fn();
    } catch {
        /* ignore media API absence (e.g. jsdom) */
    }
}

function isJsdomRuntime() {
    return typeof navigator !== "undefined" && /jsdom/i.test(String(navigator.userAgent || ""));
}

export class AudioPlayer {
    constructor(options = {}) {
        this.root = options.root;
        this.audio = options.audio || null;
        this.src = options.src || "";
        this.playbackRates = options.playbackRates || [0.8, 1.0, 1.2];
        this.defaultRate = options.defaultRate || 1.0;
        this.autoplay = Boolean(options.autoplay);
        this.autoRecover = options.autoRecover !== false;
        this.onPlay = options.onPlay;
        this.onPause = options.onPause;
        this.onEnded = options.onEnded;
        this.onError = options.onError;

        this._cleanup = [];
        this._rafId = null;
        this._recoverAttempts = 0;
        this._isDestroyed = false;
        this._wasPlayingBeforeError = false;

        this._render();
        this._bind();
        this.setSource(this.src, this.autoplay);
    }

    _render() {
        if (!(this.root instanceof HTMLElement)) {
            throw new Error("AudioPlayer root element is required");
        }

        this.root.innerHTML = `
            <div class="audio-player-mini" data-audio-player>
                <button type="button" class="audio-player-mini__play" data-audio-play aria-label="Воспроизвести">
                    <span data-audio-icon>▶</span>
                </button>
                <div class="audio-player-mini__body">
                    <canvas class="audio-player-mini__wave" data-audio-wave height="56" aria-label="Waveform"></canvas>
                    <div class="audio-player-mini__progress" data-audio-progress-track role="slider" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0" tabindex="0">
                        <div class="audio-player-mini__progress-fill" data-audio-progress-fill></div>
                    </div>
                    <div class="audio-player-mini__meta">
                        <span class="audio-player-mini__time" data-audio-time>0:00 / 0:00</span>
                        <div class="audio-player-mini__rates" data-audio-rates></div>
                    </div>
                </div>
            </div>
        `;

        this.playBtn = this.root.querySelector("[data-audio-play]");
        this.playIcon = this.root.querySelector("[data-audio-icon]");
        this.waveCanvas = this.root.querySelector("[data-audio-wave]");
        this.progressTrack = this.root.querySelector("[data-audio-progress-track]");
        this.progressFill = this.root.querySelector("[data-audio-progress-fill]");
        this.timeLabel = this.root.querySelector("[data-audio-time]");
        this.ratesWrap = this.root.querySelector("[data-audio-rates]");

        this._renderRateButtons();
    }

    _renderRateButtons() {
        if (!this.ratesWrap) return;
        this.ratesWrap.innerHTML = "";
        for (const rate of this.playbackRates) {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "audio-player-mini__rate";
            btn.dataset.rate = String(rate);
            btn.textContent = `${rate.toFixed(1)}x`;
            if (Math.abs(rate - this.defaultRate) < 0.001) {
                btn.classList.add("is-active");
            }
            btn.addEventListener("click", () => this.setPlaybackRate(rate));
            this.ratesWrap.appendChild(btn);
        }
    }

    _ensureAudio() {
        if (this.audio instanceof HTMLAudioElement) return;
        this.audio = document.createElement("audio");
        this.audio.preload = "metadata";
        this.audio.className = "audio-player-mini__native";
        this.audio.setAttribute("aria-hidden", "true");
        this.root.appendChild(this.audio);
    }

    _bind() {
        this._ensureAudio();
        if (!this.audio) return;

        const on = (target, event, handler) => {
            target.addEventListener(event, handler);
            this._cleanup.push(() => target.removeEventListener(event, handler));
        };

        on(this.playBtn, "click", () => this.toggle());
        on(this.waveCanvas, "click", (e) => this._seekFromPointer(e));
        on(this.progressTrack, "click", (e) => this._seekFromPointer(e));
        on(this.progressTrack, "keydown", (e) => {
            if (!this.audio || !Number.isFinite(this.audio.duration)) return;
            if (e.key === "ArrowRight") {
                e.preventDefault();
                this.audio.currentTime = Math.min(this.audio.duration, this.audio.currentTime + 5);
                this._updateUI();
            }
            if (e.key === "ArrowLeft") {
                e.preventDefault();
                this.audio.currentTime = Math.max(0, this.audio.currentTime - 5);
                this._updateUI();
            }
        });

        on(this.audio, "play", () => {
            this._setPlaying(true);
            this._tick();
            this.onPlay?.(this);
        });

        on(this.audio, "pause", () => {
            this._setPlaying(false);
            this._stopTick();
            this._updateUI();
            this.onPause?.(this);
        });

        on(this.audio, "ended", () => {
            this._setPlaying(false);
            this._stopTick();
            this._updateUI();
            this.onEnded?.(this);
        });

        on(this.audio, "loadedmetadata", () => {
            this._drawWaveform();
            this._updateUI();
        });

        on(this.audio, "timeupdate", () => this._updateUI());
        on(this.audio, "progress", () => this._updateUI());
        on(this.audio, "waiting", () => this.root.classList.add("is-waiting"));
        on(this.audio, "canplay", () => this.root.classList.remove("is-waiting"));

        on(this.audio, "error", () => {
            this.root.classList.remove("is-waiting");
            this._wasPlayingBeforeError = !this.audio.paused;
            if (this.autoRecover && this._recoverAttempts < 1) {
                this._recoverAttempts += 1;
                this._retryLoad();
                return;
            }
            this._setPlaying(false);
            this.onError?.(new Error("Ошибка воспроизведения аудио"), this);
        });
    }

    _retryLoad() {
        if (!this.audio || !this.src) return;
        if (isJsdomRuntime()) return;
        const cur = this.audio.currentTime || 0;
        const shouldResume = this._wasPlayingBeforeError;
        safeMediaCall(() => this.audio.load());
        const resume = async () => {
            if (!this.audio) return;
            try {
                if (Number.isFinite(this.audio.duration) && cur > 0) {
                    this.audio.currentTime = Math.min(cur, this.audio.duration || cur);
                }
                if (shouldResume) await this.audio.play();
            } catch {
                this.onError?.(new Error("Не удалось восстановить воспроизведение"), this);
            }
        };
        window.setTimeout(resume, 80);
    }

    _setPlaying(isPlaying) {
        if (!this.playBtn || !this.playIcon) return;
        this.playBtn.classList.toggle("is-playing", Boolean(isPlaying));
        this.playBtn.setAttribute("aria-label", isPlaying ? "Пауза" : "Воспроизвести");
        this.playIcon.textContent = isPlaying ? "❚❚" : "▶";
    }

    _tick() {
        this._stopTick();
        const loop = () => {
            if (this._isDestroyed || !this.audio) return;
            this._updateUI();
            if (!this.audio.paused && !this.audio.ended) {
                this._rafId = requestAnimationFrame(loop);
            }
        };
        this._rafId = requestAnimationFrame(loop);
    }

    _stopTick() {
        if (this._rafId != null) {
            cancelAnimationFrame(this._rafId);
            this._rafId = null;
        }
    }

    _seekFromPointer(event) {
        if (!this.audio || !Number.isFinite(this.audio.duration) || this.audio.duration <= 0) return;
        const target = event.currentTarget;
        if (!(target instanceof HTMLElement || target instanceof HTMLCanvasElement)) return;
        const rect = target.getBoundingClientRect();
        if (rect.width <= 0) return;
        const ratio = Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width));
        this.audio.currentTime = ratio * this.audio.duration;
        this._updateUI();
    }

    _drawWaveform() {
        if (isJsdomRuntime()) return;
        const canvas = this.waveCanvas;
        if (!(canvas instanceof HTMLCanvasElement)) return;
        const rect = canvas.getBoundingClientRect();
        const width = Math.max(240, Math.floor(rect.width || 320));
        const height = Math.max(40, Math.floor(rect.height || 56));
        const dpr = window.devicePixelRatio || 1;
        canvas.width = Math.floor(width * dpr);
        canvas.height = Math.floor(height * dpr);
        let ctx = null;
        try {
            ctx = canvas.getContext("2d");
        } catch {
            ctx = null;
        }
        if (!ctx) return;
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

        const seed = hashSeed(this.src);
        this._bars = createBars(seed, Math.max(48, Math.floor(width / 4)));
        this._paintBars();
    }

    _paintBars() {
        if (isJsdomRuntime()) return;
        const canvas = this.waveCanvas;
        if (!(canvas instanceof HTMLCanvasElement)) return;
        let ctx = null;
        try {
            ctx = canvas.getContext("2d");
        } catch {
            ctx = null;
        }
        if (!ctx) return;

        const width = canvas.width / (window.devicePixelRatio || 1);
        const height = canvas.height / (window.devicePixelRatio || 1);
        const bars = this._bars || [];
        const count = bars.length || 1;
        const gap = 2;
        const barW = Math.max(2, Math.floor((width - gap * (count - 1)) / count));
        const progress = this._progressRatio();

        ctx.clearRect(0, 0, width, height);

        let x = 0;
        for (let i = 0; i < count; i += 1) {
            const h = Math.max(6, Math.floor((height - 4) * bars[i]));
            const y = Math.floor((height - h) / 2);
            const played = i / Math.max(1, count - 1) <= progress;
            ctx.fillStyle = played ? "rgba(125, 211, 252, 0.96)" : "rgba(148, 163, 184, 0.36)";
            const r = 2;
            ctx.beginPath();
            ctx.moveTo(x + r, y);
            ctx.lineTo(x + barW - r, y);
            ctx.quadraticCurveTo(x + barW, y, x + barW, y + r);
            ctx.lineTo(x + barW, y + h - r);
            ctx.quadraticCurveTo(x + barW, y + h, x + barW - r, y + h);
            ctx.lineTo(x + r, y + h);
            ctx.quadraticCurveTo(x, y + h, x, y + h - r);
            ctx.lineTo(x, y + r);
            ctx.quadraticCurveTo(x, y, x + r, y);
            ctx.closePath();
            ctx.fill();
            x += barW + gap;
        }
    }

    _progressRatio() {
        if (!this.audio || !Number.isFinite(this.audio.duration) || this.audio.duration <= 0) return 0;
        return Math.min(1, Math.max(0, this.audio.currentTime / this.audio.duration));
    }

    _updateUI() {
        if (!this.audio) return;
        const current = this.audio.currentTime || 0;
        const duration = Number.isFinite(this.audio.duration) ? this.audio.duration : 0;
        const ratio = this._progressRatio();

        if (this.progressFill) {
            this.progressFill.style.width = `${(ratio * 100).toFixed(3)}%`;
        }
        if (this.progressTrack) {
            this.progressTrack.setAttribute("aria-valuenow", `${Math.round(ratio * 100)}`);
        }
        if (this.timeLabel) {
            this.timeLabel.textContent = `${formatTime(current)} / ${formatTime(duration)}`;
        }
        this._paintBars();
    }

    setPlaybackRate(rate) {
        if (!this.audio) return;
        const value = Number(rate) || 1;
        this.audio.playbackRate = value;
        if (this.ratesWrap) {
            this.ratesWrap.querySelectorAll(".audio-player-mini__rate").forEach((btn) => {
                btn.classList.toggle("is-active", Number(btn.dataset.rate) === value);
            });
        }
    }

    setSource(src, autoplay = false) {
        this.src = src || "";
        this._recoverAttempts = 0;
        if (!this.audio) this._ensureAudio();
        if (!this.audio) return;
        this.audio.src = this.src;
        if (!isJsdomRuntime()) {
            safeMediaCall(() => this.audio.load());
        }
        this.setPlaybackRate(this.defaultRate);
        this._drawWaveform();
        this._updateUI();
        if (autoplay) {
            this.audio.play().catch(() => {
                this.onError?.(new Error("Не удалось начать воспроизведение"), this);
            });
        }
    }

    toggle() {
        if (!this.audio) return;
        if (this.audio.paused) {
            this.audio.play().catch(() => {
                this.onError?.(new Error("Не удалось начать воспроизведение"), this);
            });
        } else {
            this.audio.pause();
        }
    }

    pause() {
        this.audio?.pause();
    }

    play() {
        if (!this.audio) return Promise.resolve();
        return this.audio.play();
    }

    destroy() {
        this._isDestroyed = true;
        this._stopTick();
        for (const fn of this._cleanup) {
            try {
                fn();
            } catch {
                /* ignore */
            }
        }
        this._cleanup = [];
        if (this.audio && this.audio.parentElement === this.root) {
            if (!isJsdomRuntime()) {
                safeMediaCall(() => this.audio.pause());
            }
            this.audio.removeAttribute("src");
            if (!isJsdomRuntime()) {
                safeMediaCall(() => this.audio.load());
            }
            this.audio.remove();
        }
        this.root.innerHTML = "";
    }
}

export default AudioPlayer;
