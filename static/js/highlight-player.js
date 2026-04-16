/**
 * @typedef {{
 *   text: string;
 *   language: "ru-RU" | "en-US" | string;
 *   start_ms: number;
 *   end_ms: number;
 * }} HighlightSegment
 */

/**
 * @typedef {{
 *   word: string;
 *   start_ms: number;
 *   end_ms: number;
 *   lang?: string;
 * }} WordAlignmentItem
 */

/**
 * @typedef {{ wordLevel?: boolean; autoScroll?: boolean }} HighlightPlayerOptions
 */

/**
 * HighlightPlayer — синхронная подсветка текста с аудио
 *
 * API:
 *   const player = new HighlightPlayer(containerEl, { wordLevel: true });
 *   player.load(audioUrl, segments);   // segments: [{text, language, start_ms, end_ms}]
 *   player.play();
 *   player.destroy();
 *
 * wordLevel: true  → каждое слово — отдельный span, время делится равномерно внутри сегмента
 * wordLevel: false → подсветка по сегментам (старое поведение)
 */
class HighlightPlayer {
    /**
     * @param {HTMLElement} containerElement
     * @param {HighlightPlayerOptions} [options]
     */
    constructor(containerElement, options = {}) {
        this.container = containerElement;
        this.wordLevel = options.wordLevel !== false; // default: true
        this.audio = null;
        this.segments = [];
        this.wordData = [];          // [{id, start_ms, end_ms}] — flat, sorted
        this.activeEl = null;
        this.currentSegmentIndex = -1;
        this._boundHandlers = {};
        this._render();
    }

    // ── DOM skeleton ─────────────────────────────────────────────────────────
    _render() {
        this.container.innerHTML = `
            <div class="highlight-player rounded-2xl border border-white/10 bg-slate-900/75 p-4 shadow-[0_14px_34px_rgba(2,6,23,0.36)] backdrop-blur-sm">
                <div class="audio-controls flex items-center gap-3 rounded-xl border border-white/10 bg-slate-950/70 p-3">
                    <button class="btn-play inline-flex h-10 w-10 items-center justify-center rounded-full border border-brand-500/45 bg-brand-500/20 text-brand-50 transition-all duration-300 hover:-translate-y-0.5 hover:bg-brand-500/35 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/50" title="Play/Pause">
                        <svg width="22" height="22" viewBox="0 0 24 24" fill="none"
                             stroke="currentColor" stroke-width="2.5" stroke-linecap="round">
                            <polygon points="5 3 19 12 5 21 5 3"></polygon>
                        </svg>
                    </button>
                    <div class="progress-bar relative h-2 flex-1 cursor-pointer overflow-hidden rounded-full bg-white/10">
                        <div class="progress-fill absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-brand-500 to-brand-700"></div>
                        <div class="progress-handle absolute top-1/2 -translate-y-1/2 h-3 w-3 rounded-full border border-white/80 bg-brand-50 shadow-[0_0_0_4px_rgba(45,108,223,0.25)]"></div>
                    </div>
                    <span class="time-display min-w-24 text-right text-xs font-semibold text-slate-300">0:00 / 0:00</span>
                </div>
                <div class="text-display mt-3 max-h-52 overflow-auto rounded-xl border border-white/10 bg-slate-950/60 p-3 text-sm leading-relaxed text-slate-200"></div>
            </div>
        `;

        this._playBtn       = this.container.querySelector('.btn-play');
        this._progressBar   = this.container.querySelector('.progress-bar');
        this._progressFill  = this.container.querySelector('.progress-fill');
        this._progressHandle = this.container.querySelector('.progress-handle');
        this._timeDisplay   = this.container.querySelector('.time-display');
        this._textDisplay   = this.container.querySelector('.text-display');

        this._playBtn.addEventListener('click', () => this.togglePlay());
        this._progressBar.addEventListener('click', (e) => this._seekByClick(e));
    }

    // ── Public API ───────────────────────────────────────────────────────────

    /**
     * @param {string} audioUrl
        * @param {HighlightSegment[]} segments
        * @param {WordAlignmentItem[] | null} [wordAlignment] - optional pre-computed [{word, start_ms, end_ms, lang}]
     *                                  from the backend; more accurate than client-side interpolation.
     */
    load(audioUrl, segments, wordAlignment = null) {
        this._teardownAudio();

        this.audio = new Audio(audioUrl);
        this.segments = segments || [];
        this._wordAlignment = wordAlignment || null;   // pre-computed backend timings
        this.activeEl = null;
        this.currentSegmentIndex = -1;

        this._boundHandlers = {
            timeupdate: this._onTimeUpdate.bind(this),
            ended:      this._onEnded.bind(this),
            playstate:  this._updatePlayButton.bind(this),
            metadata:   this._updateTimeDisplay.bind(this),
        };

        this.audio.addEventListener('timeupdate',    this._boundHandlers.timeupdate);
        this.audio.addEventListener('ended',         this._boundHandlers.ended);
        this.audio.addEventListener('play',          this._boundHandlers.playstate);
        this.audio.addEventListener('pause',         this._boundHandlers.playstate);
        this.audio.addEventListener('loadedmetadata', this._boundHandlers.metadata);

        this._renderText();
        this._updatePlayButton();
    }

    play()   { this.audio?.play(); }
    pause()  { this.audio?.pause(); }

    togglePlay() {
        if (!this.audio) return;
        this.audio.paused ? this.audio.play() : this.audio.pause();
    }

    destroy() {
        this._teardownAudio();
    }

    // ── Text rendering ───────────────────────────────────────────────────────
    _renderText() {
        const hasData = this.segments.length || this._wordAlignment?.length;
        if (!hasData) {
            this._textDisplay.innerHTML =
                '<p class="no-segments rounded-lg border border-dashed border-white/20 bg-white/5 px-3 py-2 text-sm text-slate-400">Нет данных для подсветки</p>';
            return;
        }
        if (this.wordLevel && this._wordAlignment?.length) {
            this._renderWordsFromAlignment(this._wordAlignment);
        } else if (this.wordLevel) {
            this._renderWords();          // fallback: client-side equal distribution
        } else {
            this._renderSegmentBlocks();
        }
    }

    /**
     * Word-level: split each segment's text into words,
     * distribute the segment's time range proportionally across words.
     * Result: flat array of word spans with precise (approximate) timestamps.
     */
    _renderWords() {
        this.wordData = [];
        let html = '';
        let globalIdx = 0;

        for (let i = 0; i < this.segments.length; i++) {
            const seg = this.segments[i];
            const words = seg.text.trim().split(/\s+/).filter(Boolean);
            if (!words.length) continue;

            const duration = Math.max(seg.end_ms - seg.start_ms, 1);
            const msPerWord = duration / words.length;
            const langClass = seg.language === 'en-US' ? 'lang-en' : 'lang-ru';

            for (let j = 0; j < words.length; j++) {
                const wStart = Math.round(seg.start_ms + j * msPerWord);
                const wEnd   = Math.round(seg.start_ms + (j + 1) * msPerWord);
                const id = `hp-w-${globalIdx}`;
                    html += `<span class="word ${langClass} inline-block rounded-md px-1.5 py-0.5 transition-colors duration-200" id="${id}" `
                      + `data-start="${wStart}" data-end="${wEnd}">`
                      + _escHtml(words[j]) + `</span> `;
                this.wordData.push({ id, start_ms: wStart, end_ms: wEnd });
                globalIdx++;
            }

            // Separate segments with a line break when language switches,
            // or add a small visual gap between all segments
            if (i < this.segments.length - 1) {
                const nextLang = this.segments[i + 1].language;
                html += seg.language !== nextLang ? '<br><br>' : '<br>';
            }
        }

        this._textDisplay.innerHTML = html.trim();

        // Click-to-seek on each word
        this._textDisplay.querySelectorAll('.word').forEach(el => {
            el.addEventListener('click', () => {
                if (this.audio) {
                    this.audio.currentTime = parseFloat(el.dataset.start) / 1000;
                    if (this.audio.paused) this.audio.play();
                }
            });
        });
    }

    /**
     * Render from backend-computed alignment_map.
     * Uses character-weighted timing — more accurate than equal distribution.
     * @param {Array} wordAlignment - [{word, start_ms, end_ms, lang}]
     */
    _renderWordsFromAlignment(wordAlignment) {
        this.wordData = [];
        let html = '';

        for (let i = 0; i < wordAlignment.length; i++) {
            const w = wordAlignment[i];
            const id = `hp-w-${i}`;
            const langClass = w.lang === 'en-US' ? 'lang-en' : 'lang-ru';
            html += `<span class="word ${langClass} inline-block rounded-md px-1.5 py-0.5 transition-colors duration-200" id="${id}" `
                  + `data-start="${w.start_ms}" data-end="${w.end_ms}">`
                  + _escHtml(w.word) + `</span> `;
            this.wordData.push({ id, start_ms: w.start_ms, end_ms: w.end_ms });
        }

        this._textDisplay.innerHTML = html.trim();

        this._textDisplay.querySelectorAll('.word').forEach(el => {
            el.addEventListener('click', () => {
                if (this.audio) {
                    this.audio.currentTime = parseFloat(el.dataset.start) / 1000;
                    if (this.audio.paused) this.audio.play();
                }
            });
        });
    }

    /** Segment-level fallback (original behaviour). */
    _renderSegmentBlocks() {
        this._textDisplay.innerHTML = this.segments.map((seg, idx) => {
            const langClass = seg.language === 'en-US' ? 'lang-en' : 'lang-ru';
              return `<span class="segment ${langClass} inline-block rounded-lg border border-white/10 bg-white/5 px-3 py-2 transition-colors duration-200" data-index="${idx}">`
                 + _escHtml(seg.text) + `</span>`;
        }).join(' ');

        this._textDisplay.addEventListener('click', (e) => {
            const el = e.target.closest('.segment');
            if (el && this.audio) {
                const seg = this.segments[parseInt(el.dataset.index)];
                if (seg) {
                    this.audio.currentTime = seg.start_ms / 1000;
                    if (this.audio.paused) this.audio.play();
                }
            }
        });
    }

    // ── Audio event handlers ─────────────────────────────────────────────────
    _onTimeUpdate() {
        const ms = this.audio.currentTime * 1000;
        this._updateProgress();
        this._updateTimeDisplay();
        this.wordLevel
            ? this._highlightWord(ms)
            : this._highlightSegment(ms);
    }

    _onEnded() {
        this.activeEl?.classList.remove('active');
        this.activeEl = null;
        this.currentSegmentIndex = -1;
        this._updatePlayButton();
    }

    // ── Highlight ────────────────────────────────────────────────────────────

    /** Binary search over sorted wordData. O(log n). */
    _highlightWord(ms) {
        const wd = this.wordData;
        let lo = 0, hi = wd.length - 1, found = null;
        while (lo <= hi) {
            const mid = (lo + hi) >> 1;
            if      (ms < wd[mid].start_ms) hi = mid - 1;
            else if (ms > wd[mid].end_ms)   lo = mid + 1;
            else { found = wd[mid]; break; }
        }

        const newEl = found ? document.getElementById(found.id) : null;
        if (newEl === this.activeEl) return;

        this.activeEl?.classList.remove('active');
        if (newEl) {
            newEl.classList.add('active');
            newEl.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }
        this.activeEl = newEl;
    }

    /** Segment-level linear search (segments are few, O(n) is fine). */
    _highlightSegment(ms) {
        let activeIdx = -1;
        for (let i = 0; i < this.segments.length; i++) {
            if (ms >= this.segments[i].start_ms && ms < this.segments[i].end_ms) {
                activeIdx = i; break;
            }
        }
        if (activeIdx === this.currentSegmentIndex) return;

        this._textDisplay.querySelectorAll('.segment').forEach((el, idx) => {
            el.classList.toggle('active', idx === activeIdx);
        });
        this.currentSegmentIndex = activeIdx;

        if (activeIdx >= 0) {
            const el = this._textDisplay.querySelectorAll('.segment')[activeIdx];
            el?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }
    }

    // ── Progress bar ─────────────────────────────────────────────────────────
    _updateProgress() {
        if (!this.audio?.duration) return;
        const pct = (this.audio.currentTime / this.audio.duration) * 100;
        this._progressFill.style.width = `${pct}%`;
        this._progressHandle.style.left = `${pct}%`;
    }

    _seekByClick(e) {
        if (!this.audio) return;
        const rect = this._progressBar.getBoundingClientRect();
        const pct  = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
        this.audio.currentTime = pct * (this.audio.duration || 0);
    }

    // ── Time display ─────────────────────────────────────────────────────────
    _updateTimeDisplay() {
        if (!this.audio) return;
        const cur   = _fmtTime(this.audio.currentTime);
        const total = _fmtTime(this.audio.duration || 0);
        this._timeDisplay.textContent = `${cur} / ${total}`;
    }

    // ── Play button ──────────────────────────────────────────────────────────
    _updatePlayButton() {
        if (!this.audio) return;
        const playing = !this.audio.paused;
        const icon = playing
            ? '<rect x="6" y="4" width="4" height="16"></rect><rect x="14" y="4" width="4" height="16"></rect>'
            : '<polygon points="5 3 19 12 5 21 5 3"></polygon>';
        this._playBtn.innerHTML =
            `<svg width="22" height="22" viewBox="0 0 24 24" fill="none"
                  stroke="currentColor" stroke-width="2.5" stroke-linecap="round">
                ${icon}
             </svg>`;
        this._playBtn.classList.toggle('playing', playing);
    }

    // ── Cleanup ──────────────────────────────────────────────────────────────
    _teardownAudio() {
        if (!this.audio) return;
        this.audio.pause();
        const h = this._boundHandlers;
        this.audio.removeEventListener('timeupdate',     h.timeupdate);
        this.audio.removeEventListener('ended',          h.ended);
        this.audio.removeEventListener('play',           h.playstate);
        this.audio.removeEventListener('pause',          h.playstate);
        this.audio.removeEventListener('loadedmetadata', h.metadata);
        this.audio = null;
    }
}

// ── Helpers (module-private) ──────────────────────────────────────────────────
function _escHtml(s) {
    return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function _fmtTime(sec) {
    if (!isFinite(sec)) return '0:00';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60).toString().padStart(2, '0');
    return `${m}:${s}`;
}

// CommonJS compat (Node / test env)
if (typeof module !== 'undefined' && module.exports) {
    module.exports = HighlightPlayer;
}
