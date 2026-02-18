/**
 * HighlightPlayer: синхронная подсветка текста с аудио (killer feature MVP)
 * 
 * Использование:
 * const player = new HighlightPlayer(containerElement);
 * player.load(audioUrl, segments); // segments = [{text, language, start_ms, end_ms}]
 * player.play();
 */

class HighlightPlayer {
    constructor(containerElement) {
        this.container = containerElement;
        this.audio = null;
        this.segments = [];
        this.currentSegmentIndex = -1;
        this.animationFrameId = null;
        this.render();
    }

    render() {
        this.container.innerHTML = `
            <div class="highlight-player">
                <div class="audio-controls">
                    <button class="btn-play" title="Play/Pause">
                        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <polygon points="5 3 19 12 5 21 5 3"></polygon>
                        </svg>
                    </button>
                    <div class="progress-bar">
                        <div class="progress-fill"></div>
                        <div class="progress-handle"></div>
                    </div>
                    <span class="time-display">0:00 / 0:00</span>
                </div>
                <div class="text-display"></div>
            </div>
        `;

        this.playBtn = this.container.querySelector('.btn-play');
        this.progressBar = this.container.querySelector('.progress-bar');
        this.progressFill = this.container.querySelector('.progress-fill');
        this.progressHandle = this.container.querySelector('.progress-handle');
        this.timeDisplay = this.container.querySelector('.time-display');
        this.textDisplay = this.container.querySelector('.text-display');

        this.setupEventListeners();
    }

    setupEventListeners() {
        this.playBtn.addEventListener('click', () => this.togglePlay());
        
        // Seek on progress bar click
        this.progressBar.addEventListener('click', (e) => {
            if (!this.audio) return;
            const rect = this.progressBar.getBoundingClientRect();
            const percent = (e.clientX - rect.left) / rect.width;
            this.audio.currentTime = percent * this.audio.duration;
        });

        // Segment click to jump to that time
        this.textDisplay.addEventListener('click', (e) => {
            const segmentEl = e.target.closest('.segment');
            if (segmentEl && this.audio) {
                const idx = parseInt(segmentEl.dataset.index);
                const segment = this.segments[idx];
                if (segment) {
                    this.audio.currentTime = segment.start_ms / 1000;
                    if (this.audio.paused) {
                        this.audio.play();
                    }
                }
            }
        });
    }

    load(audioUrl, segments) {
        // Clean up previous audio
        if (this.audio) {
            this.audio.pause();
            this.audio.removeEventListener('timeupdate', this.handleTimeUpdate);
            this.audio.removeEventListener('ended', this.handleEnded);
            this.audio.removeEventListener('play', this.handlePlayState);
            this.audio.removeEventListener('pause', this.handlePlayState);
        }

        this.audio = new Audio(audioUrl);
        this.segments = segments || [];
        this.currentSegmentIndex = -1;

        // Bind event handlers
        this.handleTimeUpdate = this.onTimeUpdate.bind(this);
        this.handleEnded = this.onEnded.bind(this);
        this.handlePlayState = this.updatePlayButton.bind(this);

        this.audio.addEventListener('timeupdate', this.handleTimeUpdate);
        this.audio.addEventListener('ended', this.handleEnded);
        this.audio.addEventListener('play', this.handlePlayState);
        this.audio.addEventListener('pause', this.handlePlayState);

        this.renderSegments();
        this.updatePlayButton();
    }

    renderSegments() {
        if (!this.segments || this.segments.length === 0) {
            this.textDisplay.innerHTML = '<p class="no-segments">Нет данных для подсветки</p>';
            return;
        }

        this.textDisplay.innerHTML = this.segments.map((seg, idx) => {
            const langClass = seg.language === 'ru-RU' ? 'lang-ru' : 'lang-en';
            return `<span class="segment ${langClass}" data-index="${idx}">${this.escapeHtml(seg.text)}</span>`;
        }).join(' ');
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    togglePlay() {
        if (!this.audio) return;
        if (this.audio.paused) {
            this.audio.play();
        } else {
            this.audio.pause();
        }
    }

    play() {
        if (this.audio) {
            this.audio.play();
        }
    }

    pause() {
        if (this.audio) {
            this.audio.pause();
        }
    }

    onTimeUpdate() {
        if (!this.audio) return;

        const currentMs = this.audio.currentTime * 1000;
        this.updateProgress();
        this.updateTimeDisplay();
        this.highlightCurrentSegment(currentMs);
    }

    updateProgress() {
        if (!this.audio || !this.audio.duration) return;
        const percent = (this.audio.currentTime / this.audio.duration) * 100;
        this.progressFill.style.width = `${percent}%`;
        this.progressHandle.style.left = `${percent}%`;
    }

    updateTimeDisplay() {
        if (!this.audio) return;
        const current = this.formatTime(this.audio.currentTime);
        const total = this.formatTime(this.audio.duration || 0);
        this.timeDisplay.textContent = `${current} / ${total}`;
    }

    formatTime(seconds) {
        if (isNaN(seconds)) return '0:00';
        const mins = Math.floor(seconds / 60);
        const secs = Math.floor(seconds % 60).toString().padStart(2, '0');
        return `${mins}:${secs}`;
    }

    highlightCurrentSegment(currentMs) {
        const segmentEls = this.textDisplay.querySelectorAll('.segment');
        
        // Find active segment
        let activeIdx = -1;
        for (let i = 0; i < this.segments.length; i++) {
            const seg = this.segments[i];
            if (currentMs >= seg.start_ms && currentMs < seg.end_ms) {
                activeIdx = i;
                break;
            }
        }

        // Update highlight
        if (activeIdx !== this.currentSegmentIndex) {
            segmentEls.forEach((el, idx) => {
                el.classList.toggle('active', idx === activeIdx);
            });
            this.currentSegmentIndex = activeIdx;

            // Auto-scroll to active segment
            if (activeIdx >= 0 && segmentEls[activeIdx]) {
                segmentEls[activeIdx].scrollIntoView({ behavior: 'smooth', block: 'nearest' });
            }
        }
    }

    onEnded() {
        this.currentSegmentIndex = -1;
        this.textDisplay.querySelectorAll('.segment').forEach(el => {
            el.classList.remove('active');
        });
        this.updatePlayButton();
    }

    updatePlayButton() {
        if (!this.audio) return;
        const isPlaying = !this.audio.paused;
        
        const icon = isPlaying 
            ? '<rect x="6" y="4" width="4" height="16"></rect><rect x="14" y="4" width="4" height="16"></rect>'
            : '<polygon points="5 3 19 12 5 21 5 3"></polygon>';
        
        this.playBtn.innerHTML = `
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                ${icon}
            </svg>
        `;
        this.playBtn.classList.toggle('playing', isPlaying);
    }

    destroy() {
        if (this.audio) {
            this.audio.pause();
            this.audio = null;
        }
        if (this.animationFrameId) {
            cancelAnimationFrame(this.animationFrameId);
        }
    }
}

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = HighlightPlayer;
}
