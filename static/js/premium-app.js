/**
 * PremiumTTS Application - Swiss-Quality Frontend
 * 
 * Refactored for reliability, maintainability, and performance.
 */

// ═══════════════════════════════════════════════════════════════════════════
// Configuration Constants - Swiss Made: All magic numbers in one place
// ═══════════════════════════════════════════════════════════════════════════

const CONFIG = {
    // Text limits
    MAX_TEXT_LENGTH: 50000,
    MAX_FILE_SIZE_MB: 10,
    LARGE_TEXT_THRESHOLD: 10000,
    ARTICLE_THRESHOLD: 20000,
    WARNING_THRESHOLD: 40000,
    
    // Chunking
    CHUNK_SIZE: 4000,
    CHUNK_DELAY_MS: 500,
    
    // Timeouts
    STATUS_AUTO_HIDE_MS: 5000,
    TOAST_AUTO_HIDE_MS: 4200,
    OUTPUT_TYPE_PREVIEW_MS: 3000,
    PREVIEW_ERROR_RESET_MS: 2000,
    HISTORY_RELOAD_DELAY_MS: 1000,
    PLAYER_AUTOPLAY_DELAY_MS: 120,
    
    // Debounce delays
    CHAR_COUNTER_DEBOUNCE_MS: 150,
    READER_PREVIEW_DEBOUNCE_MS: 300,
    TERM_LAYER_DEBOUNCE_MS: 200,
};

// ═══════════════════════════════════════════════════════════════════════════
// DOM Selectors - Swiss Made: Centralized element access
// ═══════════════════════════════════════════════════════════════════════════

const DOM = {
    // Form elements
    textArea: () => document.getElementById('text'),
    textFile: () => document.getElementById('textFile'),
    uploadBtn: () => document.getElementById('uploadBtn'),
    processTextBtn: () => document.getElementById('processTextBtn'),
    synthesisBtn: () => document.getElementById('synthesisBtn'),
    ttsForm: () => document.getElementById('ttsForm'),
    
    // Voice selection
    voiceGrid: () => document.getElementById('voiceGrid'),
    voiceGridRu: () => document.getElementById('voiceGridRu'),
    voiceGridEn: () => document.getElementById('voiceGridEn'),
    singleVoiceSection: () => document.getElementById('singleVoiceSection'),
    dualVoiceSection: () => document.getElementById('dualVoiceSection'),
    
    // Language & mode controls
    languageOptions: () => document.querySelectorAll('.language-option'),
    mixToggle: () => document.getElementById('mixToggle'),
    readerModeToggle: () => document.getElementById('readerModeToggle'),
    
    // Output controls
    outputTypeRadios: () => document.querySelectorAll('input[name="outputType"]'),
    formatSelect: () => document.getElementById('format'),
    sampleRateSelect: () => document.getElementById('sampleRate'),
    speedSelect: () => document.getElementById('speed'),
    emotionSelect: () => document.getElementById('emotion'),
    
    // Character counter
    charCount: () => document.getElementById('charCount'),
    maxChars: () => document.getElementById('maxChars'),
    lengthBar: () => document.getElementById('lengthBar'),
    
    // Audio player
    audioSection: () => document.getElementById('audioSection'),
    audioPlayer: () => document.getElementById('audioPlayer'),
    audioFileName: () => document.getElementById('audioFileName'),
    audioFileSize: () => document.getElementById('audioFileSize'),
    audioDownloadBtn: () => document.getElementById('audioDownloadBtn'),
    
    // Progress tracking
    progressSection: () => document.getElementById('progressSection'),
    progressFill: () => document.getElementById('progressFill'),
    progressPercent: () => document.getElementById('progressPercent'),
    progressText: () => document.getElementById('progressText'),
    currentChunk: () => document.getElementById('currentChunk'),
    totalChunks: () => document.getElementById('totalChunks'),
    estimatedTime: () => document.getElementById('estimatedTime'),
    
    // Reader mode
    readerPanel: () => document.getElementById('readerPanel'),
    readerPreview: () => document.getElementById('readerPreview'),
    readerPlayerContainer: () => document.getElementById('readerPlayerContainer'),
    readerStats: () => document.getElementById('readerStats'),
    
    // History & stats
    filesList: () => document.getElementById('filesList'),
    myHistoryList: () => document.getElementById('myHistoryList'),
    userStats: () => document.getElementById('userStats'),
    
    // Term layer
    termLayerToggle: () => document.getElementById('termLayerToggle'),
    termLayerPreview: () => document.getElementById('termLayerPreview'),

    // Status messages
    statusMessage: () => document.getElementById('statusMessage'),
    toastContainer: () => document.getElementById('toastContainer'),
};

// ═══════════════════════════════════════════════════════════════════════════
// Utilities - Swiss Made: Pure functions, no side effects
// ═══════════════════════════════════════════════════════════════════════════

const Utils = {
    /**
     * Debounce function execution
     * @param {Function} func - Function to debounce
     * @param {number} wait - Wait time in milliseconds
     * @returns {Function} Debounced function
     */
    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    },
    
    /**
     * Format file size to human-readable format
     * @param {number} bytes - Size in bytes
     * @returns {string} Formatted size
     */
    formatSize(bytes) {
        if (!bytes) return '—';
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
        return (bytes / 1024 / 1024).toFixed(1) + ' MB';
    },
    
    /**
     * Format date to locale string
     * @param {string} timestamp - ISO timestamp
     * @returns {string} Formatted date
     */
    formatDate(timestamp) {
        if (!timestamp) return '—';
        try {
            const d = new Date(timestamp);
            return isNaN(d.getTime()) ? timestamp : d.toLocaleString('ru-RU');
        } catch (_) {
            return timestamp;
        }
    },
    
    /**
     * Detect if text contains mixed languages
     * @param {string} text - Text to analyze
     * @returns {boolean} True if mixed
     */
    detectLanguageMix(text) {
        const cyrillicPattern = /[а-яё]/i;
        const latinPattern = /[a-z]/i;
        return cyrillicPattern.test(text) && latinPattern.test(text);
    },
    
    /**
     * Escape HTML special characters
     * @param {string} str - String to escape
     * @returns {string} Escaped string
     */
    escapeHtml(str) {
        return (str || '').replace(/&/g, '&amp;')
                          .replace(/</g, '&lt;')
                          .replace(/>/g, '&gt;')
                          .replace(/"/g, '&quot;')
                          .replace(/'/g, '&#039;');
    },
    
    /**
     * Safe object URL revocation with error handling
     * @param {string} url - Object URL to revoke
     */
    safeRevokeObjectURL(url) {
        if (url && url.startsWith('blob:')) {
            try {
                URL.revokeObjectURL(url);
            } catch (e) {
                console.warn('Failed to revoke object URL:', e);
            }
        }
    },
    
    /**
     * Create ripple effect on click
     * @param {MouseEvent} event - Click event
     * @param {HTMLElement} element - Target element
     */
    createRipple(event, element) {
        const rect = element.getBoundingClientRect();
        const x = event.clientX - rect.left;
        const y = event.clientY - rect.top;
        
        const ripple = document.createElement('span');
        ripple.style.position = 'absolute';
        ripple.style.left = `${x}px`;
        ripple.style.top = `${y}px`;
        ripple.style.width = '0';
        ripple.style.height = '0';
        ripple.style.borderRadius = '50%';
        ripple.style.background = 'rgba(255, 255, 255, 0.4)';
        ripple.style.transform = 'translate(-50%, -50%)';
        ripple.style.pointerEvents = 'none';
        ripple.style.animation = 'ripple 0.6s ease-out';
        
        element.style.position = 'relative';
        element.style.overflow = 'hidden';
        element.appendChild(ripple);
        
        setTimeout(() => ripple.remove(), 600);
    },
    
    /**
     * Add bounce animation to element
     * @param {HTMLElement} element - Target element
     */
    addBounce(element) {
        if (!element) return;
        element.classList.remove('animate-bounce-subtle');
        void element.offsetWidth;
        element.classList.add('animate-bounce-subtle');
        setTimeout(() => element.classList.remove('animate-bounce-subtle'), 500);
    },
    
    /**
     * Add slide-in animation to element
     * @param {HTMLElement} element - Target element
     */
    addSlideIn(element) {
        if (!element) return;
        element.classList.remove('animate-slide-in');
        void element.offsetWidth;
        element.classList.add('animate-slide-in');
    },
};

// ═══════════════════════════════════════════════════════════════════════════
// HTML Templates - Swiss Made: Reusable, consistent rendering
// ═══════════════════════════════════════════════════════════════════════════

const Templates = {
    /**
     * Render voice card HTML
     * @param {Object} voice - Voice data
     * @param {string} clickHandler - Click handler function name
     * @param {string} gradient - Background gradient CSS
     * @param {string} language - Language code for preview
     * @returns {string} Voice card HTML
     */
    voiceCard(voice, clickHandler, gradient, language) {
        const genderIcon = voice.gender === 'female' ? '♀' : '♂';
        const genderClass = voice.gender === 'male' ? 'male' : '';
        const safeId = Utils.escapeHtml(voice.id);
        const safeName = Utils.escapeHtml(voice.name);
        const safeDesc = Utils.escapeHtml(voice.description);
        
        return `
            <div class="voice-card" data-voice="${safeId}" onclick="app.${clickHandler}('${safeId}')">
                <div class="voice-avatar" style="background: ${gradient};">${voice.emoji}</div>
                <div class="voice-name">${safeName}</div>
                <span class="voice-badge ${genderClass}">${genderIcon}</span>
                <div class="voice-desc">${safeDesc}</div>
                <button class="voice-preview-btn" onclick="event.stopPropagation(); app.playVoicePreview('${safeId}', '${language}');" title="Прослушать">
                    <i class="fas fa-play"></i>
                </button>
            </div>
        `;
    },
    
    /**
     * Render empty state message
     * @param {string} icon - Font Awesome icon class
     * @param {string} message - Message text
     * @returns {string} Empty state HTML
     */
    emptyState(icon, message) {
        return `
            <div class="flex flex-col items-center gap-3 py-8 text-slate-400">
                <i class="fas ${icon} text-3xl opacity-40"></i>
                <p class="text-sm m-0">${Utils.escapeHtml(message)}</p>
            </div>
        `;
    },
    
    /**
     * Render language pill badge
     * @param {string} lang - Language code
     * @returns {string} Language pill HTML
     */
    languagePill(lang) {
        if (!lang) return '';
        const config = {
            'ru-RU': { class: 'ru', label: '🇷🇺 RU' },
            'en-US': { class: 'en', label: '🇺🇸 EN' },
            'mixed': { class: 'mixed', label: '🌐 Mix' },
        };
        const { class: cls, label } = config[lang] || { class: '', label: lang };
        return `<span class="lang-pill ${cls}">${label}</span>`;
    },
    
    /**
     * Render file history item
     * @param {Object} file - File data
     * @returns {string} File item HTML
     */
    fileHistoryItem(file) {
        const safeName = Utils.escapeHtml(file.filename || '');
        const safePreview = file.text_preview
            ? `<div class="text-[0.78rem] text-slate-400 mt-1 italic">"${Utils.escapeHtml((file.text_preview + '').substring(0, 55))}…"</div>`
            : '';
        
        return `
            <div class="file-item" style="margin-bottom: 0.75rem;">
                <div class="file-info">
                    <div class="file-icon"><i class="fas fa-file-audio"></i></div>
                    <div class="file-details">
                        <h4 style="font-size: 0.9rem;font-weight:600;">${safeName}</h4>
                        <div class="file-meta" style="display:flex;align-items:center;gap:0.4rem;flex-wrap:wrap;margin-top:0.2rem;">
                            ${Templates.languagePill(file.language)}
                            <span>${Utils.escapeHtml(file.voice || '')}</span>
                            <span>·</span>
                            <span>${Utils.formatSize(file.file_size)}</span>
                            <span>·</span>
                            <span>${Utils.formatDate(file.created_at)}</span>
                        </div>
                        ${safePreview}
                    </div>
                </div>
                <div class="file-actions">
                    <button class="action-btn play-btn" onclick="app.playFile('${safeName.replace(/'/g, "\\'")}')">
                        <i class="fas fa-play"></i> Play
                    </button>
                    <a href="/audio/${safeName}" download class="action-btn download-btn">
                        <i class="fas fa-download"></i>
                    </a>
                </div>
            </div>
        `;
    },
    
    /**
     * Render statistics card
     * @param {string} icon - Font Awesome icon
     * @param {string|number} value - Stat value
     * @param {string} label - Stat label
     * @param {string} [color] - Optional color
     * @returns {string} Stat card HTML
     */
    statCard(icon, value, label, color = '') {
        const colorStyle = color ? `style="color:${color}"` : '';
        return `
            <div class="stat-card">
                <i class="fas ${icon} stat-icon" ${colorStyle}></i>
                <div class="stat-value" ${colorStyle}>${value}</div>
                <div class="stat-label">${Utils.escapeHtml(label)}</div>
            </div>
        `;
    },
};

// ═══════════════════════════════════════════════════════════════════════════
// Main Application Class - Swiss Made: Clean separation of concerns
// ═══════════════════════════════════════════════════════════════════════════

class PremiumTTSApp {
    constructor() {
        this.appName = 'MAgNOlia TTS';
        
        // State management
        this.state = {
            currentLanguage: 'ru-RU',
            selectedVoice: null,
            selectedVoiceRu: null,
            selectedVoiceEn: null,
            mixedLanguageMode: false,
            isProcessing: false,
            readerModeActive: false,
            termLayerActive: false,
        };
        
        // Runtime resources (need cleanup)
        this.resources = {
            currentController: null,
            currentPreviewAudio: null,
            currentPreviewBtn: null,
            currentAudioUrl: null,
            readerPlayer: null,
        };
        
        // Analytics
        this.analytics = {
            sessionStart: Date.now(),
            events: [],
            synthCount: 0,
            errorCount: 0,
        };
        
        // Health monitoring
        this.health = {
            status: 'unknown',
            lastCheck: null,
            autoCheckInterval: null,
            consecutiveFailures: 0,
        };
        
        // Voice data
        this.voices = {
            'ru-RU': [
                { id: 'oksana', name: 'Оксана', category: 'Standard', gender: 'female', description: 'Женский голос высокого качества', emoji: '👩', premium: false },
                { id: 'alena', name: 'Алена', category: 'Standard', gender: 'female', description: 'Приятный женский голос', emoji: '👩', premium: false },
                { id: 'filipp', name: 'Филипп', category: 'Standard', gender: 'male', description: 'Мужской голос среднего тембра', emoji: '👨', premium: false },
                { id: 'jane', name: 'Джейн', category: 'Standard', gender: 'female', description: 'Энергичный женский голос', emoji: '👩', premium: false }
            ],
            'en-US': [
                { id: 'john', name: 'John', category: 'Standard', gender: 'male', description: 'Classic American male voice', emoji: '👨', premium: false },
                { id: 'lea', name: 'Lea', category: 'Standard', gender: 'female', description: 'Professional female voice', emoji: '👩', premium: false },
                { id: 'brian', name: 'Brian', category: 'Standard', gender: 'male', description: 'Friendly American male voice', emoji: '👨', premium: false },
                { id: 'linda', name: 'Linda', category: 'Standard', gender: 'female', description: 'Warm female voice', emoji: '👩', premium: false }
            ]
        };
        
        // Debounced handlers
        this.debouncedUpdateCharCounter = Utils.debounce(
            () => this.updateCharCounter(),
            CONFIG.CHAR_COUNTER_DEBOUNCE_MS
        );
        
        this.debouncedUpdateReaderPreview = Utils.debounce(
            () => this.updateReaderPreview(),
            CONFIG.READER_PREVIEW_DEBOUNCE_MS
        );

        this.debouncedUpdateTermLayer = Utils.debounce(
            () => this.updateTermLayer(),
            CONFIG.TERM_LAYER_DEBOUNCE_MS
        );

        this.init();
    }
    
    /**
     * Initialize application
     */
    init() {
        // Start health monitoring
        this.startHealthMonitoring();
        this.setupEventListeners();
        this.updateVoiceGrid();
        this.loadFileHistory();
        this.loadMyHistory();
        this.loadUserStats();
        this.updateCharCounter();
        this.registerServiceWorker();
        this.setupConnectivityStatus();
    }
    
    /**
     * Clean up resources before destruction
     */
    destroy() {
        // Stop health monitoring
        this.stopHealthMonitoring();
        
        // Revoke audio URLs
        Utils.safeRevokeObjectURL(this.resources.currentAudioUrl);
        if (this.resources.currentPreviewAudio) {
            try {
                this.resources.currentPreviewAudio.pause();
                Utils.safeRevokeObjectURL(this.resources.currentPreviewAudio.src);
            } catch (e) {
                console.warn('Failed to cleanup preview audio:', e);
            }
        }
        
        // Abort ongoing synthesis
        if (this.resources.currentController) {
            this.resources.currentController.abort();
        }
        
        // Destroy reader player
        if (this.resources.readerPlayer) {
            this.resources.readerPlayer.destroy();
        }
    }
    
    // ═══════════════════════════════════════════════════════════════════════
    // Event Setup
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Setup all event listeners
     */
    setupEventListeners() {
        // Language toggle
        DOM.languageOptions().forEach(btn => {
            btn.addEventListener('click', (e) => this.switchLanguage(e.target.dataset.lang));
        });
        
        // Mixed language toggle
        DOM.mixToggle()?.addEventListener('click', () => this.toggleMixedLanguage());
        
        // Reader mode toggle
        DOM.readerModeToggle()?.addEventListener('click', () => this.toggleReaderMode());
        DOM.processTextBtn()?.addEventListener('click', () => this.processPlainTextToReader());
        
        // Form submission
        DOM.ttsForm()?.addEventListener('submit', (e) => this.handleSubmit(e));
        
        // Text area changes with debounce
        DOM.textArea()?.addEventListener('input', () => {
            this.debouncedUpdateCharCounter();
            if (this.state.readerModeActive) {
                this.debouncedUpdateReaderPreview();
            }
            if (this.state.termLayerActive) {
                this.debouncedUpdateTermLayer();
            }
        });

        // Term layer toggle
        DOM.termLayerToggle()?.setAttribute('aria-pressed', 'false');
        DOM.termLayerToggle()?.addEventListener('click', () => this.toggleTermLayer());
        
        // File upload
        DOM.uploadBtn()?.addEventListener('click', () => DOM.textFile()?.click());
        DOM.textFile()?.addEventListener('change', (e) => this.handleFileUpload(e));
        
        // Output type
        DOM.outputTypeRadios().forEach(radio => {
            radio.addEventListener('change', () => this.updateOutputTypePreview());
        });

        // Global ripple feedback for interactive elements
        document.addEventListener('click', (event) => {
            const target = event.target.closest('.synthesis-btn, .action-btn, .voice-card, #readerModeToggle, .language-option');
            if (target) {
                Utils.createRipple(event, target);
            }
        });
    }
    
    // ═══════════════════════════════════════════════════════════════════════
    // Voice Management - Centralized rendering
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Render voice grid
     * @param {Array} voices - Voice array
     * @param {HTMLElement} container - Container element
     * @param {string} clickHandler - Click handler method name
     * @param {string} gradient - CSS gradient
     * @param {string} language - Language code
     */
    renderVoiceGrid(voices, container, clickHandler, gradient, language) {
        if (!voices || voices.length === 0) {
            container.innerHTML = Templates.emptyState('fa-microphone-slash', 'Нет доступных голосов');
            return;
        }
        
        container.innerHTML = voices
            .map(voice => Templates.voiceCard(voice, clickHandler, gradient, language))
            .join('');

        Utils.addSlideIn(container);
    }
    
    /**
     * Update single-language voice grid
     */
    updateVoiceGrid() {
        const grid = DOM.voiceGrid();
        if (!grid) return;
        
        const allVoices = this.voices[this.state.currentLanguage] || [];
        const gradient = 'linear-gradient(135deg, #f093fb 0%, #f5576c 100%)';
        
        this.renderVoiceGrid(allVoices, grid, 'selectVoice', gradient, this.state.currentLanguage);
        
        // Auto-select first voice if none selected
        if (!this.state.selectedVoice || !allVoices.find(v => v.id === this.state.selectedVoice)) {
            if (allVoices.length > 0) {
                this.selectVoice(allVoices[0].id);
            }
        } else {
            this.selectVoice(this.state.selectedVoice);
        }
    }
    
    /**
     * Update dual-language voice grids
     */
    updateDualVoiceGrids() {
        const gridRu = DOM.voiceGridRu();
        const gridEn = DOM.voiceGridEn();
        if (!gridRu || !gridEn) return;
        
        const ru = this.voices['ru-RU'] || [];
        const en = this.voices['en-US'] || [];
        
        this.renderVoiceGrid(ru, gridRu, 'selectVoiceRu', 'linear-gradient(135deg, #a855f7 0%, #ec4899 100%)', 'ru-RU');
        this.renderVoiceGrid(en, gridEn, 'selectVoiceEn', 'linear-gradient(135deg, #3b82f6 0%, #06b6d4 100%)', 'en-US');
        
        // Auto-select default voices
        if (ru.length && (!this.state.selectedVoiceRu || !ru.find(v => v.id === this.state.selectedVoiceRu))) {
            const def = ru.find(v => v.id === 'oksana') || ru[0];
            this.selectVoiceRu(def.id);
        } else if (this.state.selectedVoiceRu) {
            this.selectVoiceRu(this.state.selectedVoiceRu);
        }
        
        if (en.length && (!this.state.selectedVoiceEn || !en.find(v => v.id === this.state.selectedVoiceEn))) {
            const def = en.find(v => v.id === 'john') || en[0];
            this.selectVoiceEn(def.id);
        } else if (this.state.selectedVoiceEn) {
            this.selectVoiceEn(this.state.selectedVoiceEn);
        }
    }
    
    /**
     * Select voice in single mode
     * @param {string} voiceId - Voice ID
     */
    selectVoice(voiceId) {
        this.state.selectedVoice = voiceId;
        DOM.voiceGrid()?.querySelectorAll('.voice-card').forEach(card => {
            card.classList.toggle('selected', card.dataset.voice === voiceId);
        });
    }
    
    /**
     * Select Russian voice in mixed mode
     * @param {string} voiceId - Voice ID
     */
    selectVoiceRu(voiceId) {
        this.state.selectedVoiceRu = voiceId;
        DOM.voiceGridRu()?.querySelectorAll('.voice-card').forEach(card => {
            card.classList.toggle('selected', card.dataset.voice === voiceId);
        });
    }
    
    /**
     * Select English voice in mixed mode
     * @param {string} voiceId - Voice ID
     */
    selectVoiceEn(voiceId) {
        this.state.selectedVoiceEn = voiceId;
        DOM.voiceGridEn()?.querySelectorAll('.voice-card').forEach(card => {
            card.classList.toggle('selected', card.dataset.voice === voiceId);
        });
    }
    
    // ═══════════════════════════════════════════════════════════════════════
    // Language & Mode Management
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Switch language
     * @param {string} lang - Language code
     */
    switchLanguage(lang) {
        this.state.currentLanguage = lang;
        this.trackEvent('language_change', { language: lang });
        
        // Update UI
        DOM.languageOptions().forEach(btn => {
            btn.classList.toggle('active', btn.dataset.lang === lang);
        });
        
        this.updateVoiceGrid();
        
        // Update placeholder
        const textArea = DOM.textArea();
        if (textArea) {
            textArea.placeholder = lang === 'ru-RU'
                ? 'Введите текст для синтеза речи... You can also mix English and Russian text!'
                : 'Enter text for speech synthesis... Вы также можете смешивать английский и русский текст!';
        }
    }
    
    /**
     * Toggle mixed language mode
     */
    toggleMixedLanguage() {
        this.state.mixedLanguageMode = !this.state.mixedLanguageMode;
        const toggle = DOM.mixToggle();
        toggle?.classList.toggle('active', this.state.mixedLanguageMode);
        
        const singleSection = DOM.singleVoiceSection();
        const dualSection = DOM.dualVoiceSection();
        
        if (this.state.mixedLanguageMode) {
            singleSection?.classList.add('hidden');
            dualSection?.classList.remove('hidden');
            dualSection?.classList.add('animate-slide-in');
            this.updateDualVoiceGrids();
            this.showStatus('🇷🇺🇺🇸 Mixed language: выберите голос для русского и для английского — нативные акценты.', 'success');
        } else {
            singleSection?.classList.remove('hidden');
            singleSection?.classList.add('animate-slide-in');
            dualSection?.classList.add('hidden');
            this.updateVoiceGrid();
            this.showStatus('Single language mode enabled', 'info');
        }
    }
    
    /**
     * Toggle reader mode
     */
    toggleReaderMode() {
        this.state.readerModeActive = !this.state.readerModeActive;
        const toggle = DOM.readerModeToggle();
        const panel = DOM.readerPanel();
        
        toggle?.classList.toggle('reader-active', this.state.readerModeActive);
        toggle?.classList.toggle('ring-2', this.state.readerModeActive);
        toggle?.classList.toggle('ring-indigo-400', this.state.readerModeActive);
        toggle?.classList.toggle('bg-indigo-500/30', this.state.readerModeActive);
        
        // Add bounce animation to toggle button
        Utils.addBounce(toggle);
        
        if (this.state.readerModeActive) {
            panel?.classList.remove('hidden');
            panel?.classList.add('block');
            Utils.addSlideIn(panel);
            this.updateReaderPreview();
            setTimeout(() => {
                panel?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
            }, 100);
            this.showStatus('✨ Режим чтения включён! Нажмите «Synthesize Speech» для синхронной подсветки.', 'info');
        } else {
            panel?.classList.add('hidden');
            panel?.classList.remove('block');
            if (this.resources.readerPlayer) {
                this.resources.readerPlayer.destroy();
                this.resources.readerPlayer = null;
            }
        }
    }

    /**
     * Plain text workflow: build reader HTML without synthesis.
     */
    processPlainTextToReader() {
        const text = DOM.textArea()?.value.trim() || '';
        const panel = DOM.readerPanel();

        if (!text) {
            this.showStatus('Сначала вставьте текст в поле ввода.', 'warning');
            return;
        }

        if (!this.state.readerModeActive) {
            this.state.readerModeActive = true;
            const toggle = DOM.readerModeToggle();
            toggle?.classList.add('reader-active', 'ring-2', 'ring-indigo-400', 'bg-indigo-500/30');
        }

        panel?.classList.remove('hidden');
        panel?.classList.add('block');
        Utils.addSlideIn(panel);

        this.updateReaderPreview();
        this.trackEvent('reader_plain_text_render', {
            textLength: text.length,
            languageMixed: Utils.detectLanguageMix(text),
        });

        setTimeout(() => {
            panel?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }, 80);

        this.showStatus('✅ Текст обработан: HTML-подсветка построена без синтеза аудио.', 'success');
    }
    
    // Will continue with remaining methods...
    // This is part 1 of the refactored file
    
    // ═══════════════════════════════════════════════════════════════════════
    // Character Counter
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Update character counter UI
     */
    updateCharCounter() {
        const text = DOM.textArea()?.value || '';
        const counter = DOM.charCount();
        const lengthBar = DOM.lengthBar();
        const maxCharsSpan = DOM.maxChars();
        
        if (!counter || !lengthBar) return;
        
        counter.textContent = text.length;
        
        // Update progress bar
        const percentage = Math.min((text.length / CONFIG.MAX_TEXT_LENGTH) * 100, 100);
        lengthBar.style.width = `${percentage}%`;
        
        // Change color based on length
        if (text.length > CONFIG.WARNING_THRESHOLD) {
            counter.style.color = 'var(--danger)';
        } else if (text.length > CONFIG.ARTICLE_THRESHOLD) {
            counter.style.color = 'var(--warning)';
        } else {
            counter.style.color = 'var(--text-secondary)';
        }
        
        // Show different max chars based on length
        if (maxCharsSpan) {
            if (text.length > 30000) {
                maxCharsSpan.textContent = `${CONFIG.MAX_TEXT_LENGTH} (Large Document Mode)`;
            } else if (text.length > CONFIG.LARGE_TEXT_THRESHOLD) {
                maxCharsSpan.textContent = `${CONFIG.MAX_TEXT_LENGTH} (Article Mode)`;
            } else {
                maxCharsSpan.textContent = CONFIG.MAX_TEXT_LENGTH.toString();
            }
        }
    }
    
    /**
     * Update reader mode preview
     */
    updateReaderPreview() {
        if (!this.state.readerModeActive) return;
        
        const text = DOM.textArea()?.value.trim() || '';
        const preview = DOM.readerPreview();
        const container = DOM.readerPlayerContainer();
        
        if (!preview || !container) return;
        
        if (text) {
            const { html, wordCount, enTerms } = PremiumTTSApp.textToSmartSpans(text);
            preview.innerHTML = html;
            container.innerHTML = '';
            if (this.resources.readerPlayer) {
                this.resources.readerPlayer.destroy();
                this.resources.readerPlayer = null;
            }
            this._updateReaderStats(wordCount, enTerms, null);
        }
    }
    
    /**
     * Toggle term layer visibility
     */
    toggleTermLayer() {
        this.state.termLayerActive = !this.state.termLayerActive;
        const toggle = DOM.termLayerToggle();
        const preview = DOM.termLayerPreview();

        toggle?.classList.toggle('term-layer-active', this.state.termLayerActive);
        toggle?.setAttribute('aria-pressed', this.state.termLayerActive ? 'true' : 'false');

        if (this.state.termLayerActive) {
            preview?.classList.remove('hidden');
            Utils.addSlideIn(preview);
            this.updateTermLayer();
        } else {
            preview?.classList.add('hidden');
        }
    }

    /**
     * Render term layer: highlight Latin (EN) words in the input text
     */
    updateTermLayer() {
        const preview = DOM.termLayerPreview();
        if (!preview || !this.state.termLayerActive) return;

        const text = DOM.textArea()?.value || '';
        if (!text.trim()) {
            preview.innerHTML = '<span class="term-layer-empty">Введите текст выше — EN-слова подсветятся автоматически...</span>';
            return;
        }

        // Escape HTML, then wrap Latin sequences in highlight spans
        const escaped = text
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;');

        const html = escaped
            .replace(/[A-Za-z][A-Za-z'\-]*/g, '<span class="term-en">$&</span>')
            .replace(/\n/g, '<br>');

        preview.innerHTML = html;
    }

    /**
     * Update output type preview
     */
    updateOutputTypePreview() {
        const outputType = document.querySelector('input[name="outputType"]:checked')?.value || 'combined';
        const text = DOM.textArea()?.value || '';
        const estimatedChunks = Math.ceil(text.length / CONFIG.CHUNK_SIZE) || 1;
        
        if (outputType === 'separate' && estimatedChunks > 1) {
            this.showStatus(
                `📂 Режим «Отдельные части»: будет создано ${estimatedChunks} отдельных файлов + 1 общий (${estimatedChunks + 1} всего)`,
                'info'
            );
        } else if (outputType === 'combined') {
            this.showStatus(`🎵 Режим «Единый файл»: будет создан 1 итоговый аудиофайл`, 'info');
        }
    }
    
    // ═══════════════════════════════════════════════════════════════════════
    // File Upload
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Handle file upload
     * @param {Event} event - File input change event
     */
    async handleFileUpload(event) {
        const file = event.target.files?.[0];
        if (!file) return;
        
        // Check file size
        if (file.size > CONFIG.MAX_FILE_SIZE_MB * 1024 * 1024) {
            this.showStatus(`File too large. Maximum size is ${CONFIG.MAX_FILE_SIZE_MB}MB.`, 'error');
            return;
        }
        
        this.showStatus('📁 Loading file...', 'info');
        
        try {
            const text = await this.readFileAsText(file);
            const textarea = DOM.textArea();
            
            if (!textarea) return;
            
            if (text.length > CONFIG.MAX_TEXT_LENGTH) {
                const truncated = text.substring(0, CONFIG.MAX_TEXT_LENGTH);
                textarea.value = truncated;
                this.showStatus(
                    `⚠️ File truncated to ${CONFIG.MAX_TEXT_LENGTH.toLocaleString()} characters. Original: ${text.length.toLocaleString()} chars`,
                    'warning'
                );
            } else {
                textarea.value = text;
                this.showStatus(
                    `✅ File loaded successfully! ${text.length.toLocaleString()} characters`,
                    'success'
                );
            }
            
            this.updateCharCounter();

            if (this.state.readerModeActive) {
                this.updateReaderPreview();
            }
            if (this.state.termLayerActive) {
                this.updateTermLayer();
            }
            
            // Auto-detect mixed language
            if (Utils.detectLanguageMix(text) && !this.state.mixedLanguageMode) {
                this.toggleMixedLanguage();
                this.showStatus('🌐 Mixed language detected and enabled automatically', 'info');
            }
            
        } catch (error) {
            this.showStatus(`❌ Error loading file: ${error.message}`, 'error');
        } finally {
            // Clear file input
            event.target.value = '';
        }
    }
    
    /**
     * Read file as text
     * @param {File} file - File to read
     * @returns {Promise<string>} File content
     */
    readFileAsText(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = (e) => resolve(e.target.result);
            reader.onerror = () => reject(new Error('Failed to read file'));
            reader.readAsText(file, 'utf-8');
        });
    }
    
    // ═══════════════════════════════════════════════════════════════════════
    // Voice Preview - WITH MEMORY LEAK PROTECTION
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Play voice preview with automatic cleanup
     * @param {string} voiceId - Voice ID
     * @param {string} language - Language code
     */
    async playVoicePreview(voiceId, language) {
        // Find the button element
        const allBtns = document.querySelectorAll('.voice-preview-btn');
        let btn = null;
        allBtns.forEach(b => {
            const card = b.closest('.voice-card');
            if (card && card.dataset.voice === voiceId) {
                btn = b;
            }
        });
        
        if (!btn) return;
        
        // Stop currently playing preview
        if (this.resources.currentPreviewAudio && !this.resources.currentPreviewAudio.paused) {
            this.resources.currentPreviewAudio.pause();
            this.resources.currentPreviewAudio.currentTime = 0;
            Utils.safeRevokeObjectURL(this.resources.currentPreviewAudio.src);
            
            if (this.resources.currentPreviewBtn) {
                this.resources.currentPreviewBtn.classList.remove('playing');
                this.resources.currentPreviewBtn.innerHTML = '<i class="fas fa-play"></i>';
            }
            
            // If clicking the same button, just stop
            if (this.resources.currentPreviewBtn === btn) {
                this.resources.currentPreviewBtn = null;
                this.resources.currentPreviewAudio = null;
                return;
            }
        }
        
        // Show loading state
        btn.classList.add('loading');
        btn.innerHTML = '<i class="fas fa-circle-notch fa-spin"></i>';
        
        try {
            const langParam = (language === 'ru-RU' || language === 'en-US') ? language : 'ru-RU';
            const response = await fetch(`/api/voice-preview/${voiceId}?language=${encodeURIComponent(langParam)}`);
            
            if (!response.ok) {
                throw new Error('Failed to generate preview');
            }
            
            const blob = await response.blob();
            const audioUrl = URL.createObjectURL(blob);
            
            const audio = new Audio(audioUrl);
            this.resources.currentPreviewAudio = audio;
            this.resources.currentPreviewBtn = btn;
            
            btn.classList.remove('loading');
            btn.classList.add('playing');
            btn.innerHTML = '<i class="fas fa-stop"></i>';
            
            audio.onended = () => {
                btn.classList.remove('playing');
                btn.innerHTML = '<i class="fas fa-play"></i>';
                Utils.safeRevokeObjectURL(audioUrl);
                this.resources.currentPreviewBtn = null;
                this.resources.currentPreviewAudio = null;
            };
            
            await audio.play();
            
        } catch (error) {
            console.error('Preview error:', error);
            btn.classList.remove('loading', 'playing');
            btn.innerHTML = '<i class="fas fa-exclamation-triangle"></i>';
            setTimeout(() => {
                btn.innerHTML = '<i class="fas fa-play"></i>';
            }, CONFIG.PREVIEW_ERROR_RESET_MS);
        }
    }
    
    // ═══════════════════════════════════════════════════════════════════════
    // Main Synthesis Handler - REFACTORED  
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Handle form submission
     * @param {Event} e - Submit event
     */
    async handleSubmit(e) {
        e.preventDefault();
        
        if (this.state.isProcessing) return;
        
        // Validate input
        const validationError = this._validateSynthesisInput();
        if (validationError) {
            this.showStatus(validationError, 'error');
            return;
        }
        
        const text = DOM.textArea()?.value.trim() || '';
        const isLargeText = text.length > CONFIG.LARGE_TEXT_THRESHOLD;
        
        if (isLargeText) {
            this.showProgressSection(text.length);
        }
        
        this.startProcessing();
        this.trackEvent('synthesis_start', {
            textLength: text.length,
            language: this.state.currentLanguage,
            mixedMode: this.state.mixedLanguageMode,
            isLargeText,
        });
        
        try {
            const formData = this._buildSynthesisFormData(text);
            
            // Reader Mode path
            if (this.state.readerModeActive) {
                await this._handleReaderModeSynthesis(formData);
                return;
            }
            
            // Standard synthesis path
            const response = isLargeText
                ? await this.processBatchSynthesis(formData)
                : await this._fetchSynthesis(formData);
            
            if (!response.ok) {
                throw await this.parseApiError(response);
            }
            
            await this._handleSynthesisSuccess(response);
            
        } catch (error) {
            this._handleSynthesisError(error, text.length);
        } finally {
            this.stopProcessing();
            this.hideProgressSection();
        }
    }
    
    /**
     * Validate synthesis input
     * @returns {string|null} Error message or null if valid
     * @private
     */
    _validateSynthesisInput() {
        const text = DOM.textArea()?.value.trim() || '';
        
        if (!text) {
            return 'Please enter text to synthesize';
        }
        
        if (text.length > CONFIG.MAX_TEXT_LENGTH) {
            return `Text is too long (max ${CONFIG.MAX_TEXT_LENGTH.toLocaleString()} characters)`;
        }
        
        if (!this.state.mixedLanguageMode && !this.state.selectedVoice) {
            return 'Please select a voice';
        }
        
        if (this.state.mixedLanguageMode && (!this.state.selectedVoiceRu || !this.state.selectedVoiceEn)) {
            return 'Выберите голос для русского и для английского';
        }
        
        return null;
    }
    
    /**
     * Build FormData for synthesis request
     * @param {string} text - Text to synthesize
     * @returns {FormData} Form data
     * @private
     */
    _buildSynthesisFormData(text) {
        const formData = new FormData();
        formData.append('text', text);
        
        if (this.state.mixedLanguageMode) {
            formData.append('voice', this.state.selectedVoiceRu);
            formData.append('voiceRu', this.state.selectedVoiceRu);
            formData.append('voiceEn', this.state.selectedVoiceEn);
            formData.append('language', 'mixed');
            formData.append('primaryLanguage', this.state.currentLanguage);
        } else {
            formData.append('voice', this.state.selectedVoice);
            formData.append('language', this.state.currentLanguage);
        }
        
        formData.append('format', DOM.formatSelect()?.value || 'mp3');
        formData.append('sampleRate', DOM.sampleRateSelect()?.value || '48000');
        formData.append('speed', DOM.speedSelect()?.value || '1.0');
        formData.append('emotion', DOM.emotionSelect()?.value || 'neutral');
        formData.append('fileName', '');
        
        const outputType = document.querySelector('input[name="outputType"]:checked')?.value || 'combined';
        formData.append('outputType', outputType);
        
        return formData;
    }
    
    /**
     * Fetch synthesis from backend
     * @param {FormData} formData - Form data
     * @returns {Promise<Response>} Fetch response
     * @private
     */
    async _fetchSynthesis(formData) {
        this.resources.currentController = new AbortController();
        return await fetch('/synthesize_premium', {
            method: 'POST',
            body: formData,
            signal: this.resources.currentController.signal,
        });
    }
    
    /**
     * Handle reader mode synthesis
     * @param {FormData} formData - Form data
     * @private
     */
    async _handleReaderModeSynthesis(formData) {
        this.resources.currentController = new AbortController();
        const response = await fetch('/synthesize_v2', {
            method: 'POST',
            body: formData,
            signal: this.resources.currentController.signal,
        });
        
        if (!response.ok) {
            throw await this.parseApiError(response);
        }
        
        const data = await response.json();
        this.setupReaderPlayer(data);
        
        const segmentCount = data.segments?.length || 0;
        const wordCount = (data.segments || []).reduce(
            (a, s) => a + s.text.trim().split(/\s+/).length,
            0
        );
        
        this.showStatus(
            `✅ Режим чтения: ${segmentCount} сегментов · ${wordCount} слов`,
            'success'
        );
        
        this.analytics.synthCount++;
        this.trackEvent('synthesis_reader', {
            textLength: formData.get('text').length,
            segments: segmentCount,
        });
        
        setTimeout(() => {
            this.loadFileHistory();
            this.loadMyHistory();
            this.loadUserStats();
        }, CONFIG.HISTORY_RELOAD_DELAY_MS);
    }
    
    /**
     * Handle successful synthesis
     * @param {Response} response - Fetch response
     * @private
     */
    async _handleSynthesisSuccess(response) {
        const contentDisposition = response.headers.get('content-disposition');
        const outputTypeUsed = response.headers.get('x-output-type') || 'combined';
        const savedFilesCount = parseInt(response.headers.get('x-saved-files-count')) || 1;
        
        let filename = 'audio_file';
        if (contentDisposition) {
            const match = contentDisposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
            if (match && match[1]) {
                filename = match[1].replace(/['"]/g, '');
            }
        }
        
        const blob = await response.blob();
        const audioUrl = URL.createObjectURL(blob);
        
        // RevOKE old URL if exists
        Utils.safeRevokeObjectURL(this.resources.currentAudioUrl);
        this.resources.currentAudioUrl = audioUrl;
        
        this.setupAudioPlayer(audioUrl, filename, blob.size);
        
        // Show success message
        let successMessage = '✅ Speech synthesis completed!';
        if (outputTypeUsed === 'separate' && savedFilesCount > 1) {
            const separateFilesCount = savedFilesCount - 1;
            successMessage += `<br>📂 <strong>Files created:</strong><br>`;
            successMessage += `&nbsp;&nbsp;• ${separateFilesCount} separate parts<br>`;
            successMessage += `&nbsp;&nbsp;• 1 combined file<br>`;
            successMessage += `📄 <strong>Main file:</strong> ${filename}<br>`;
            successMessage += `📊 Size: ${Utils.formatSize(blob.size)}`;
        } else {
            successMessage += `<br>🎵 <strong>File:</strong> ${filename}<br>`;
            successMessage += `📊 Size: ${Utils.formatSize(blob.size)}`;
        }
        
        this.showStatus(successMessage, 'success');
        
        this.analytics.synthCount++;
        this.trackEvent('synthesis_success', {
            textLength: DOM.textArea()?.value.length || 0,
            fileSize: blob.size,
            outputType: outputTypeUsed,
            filesCount: savedFilesCount,
        });
        
        setTimeout(() => {
            this.loadFileHistory();
            this.loadMyHistory();
            this.loadUserStats();
        }, CONFIG.HISTORY_RELOAD_DELAY_MS);
    }
    
    /**
     * Handle synthesis error
     * @param {Error} error - Error object
     * @param {number} textLength - Text length
     * @private
     */
    _handleSynthesisError(error, textLength) {
        if (error.name === 'AbortError') {
            this.showStatus('Synthesis cancelled', 'warning');
            this.trackEvent('synthesis_cancelled');
        } else {
            this.showStatus(`❌ ${error.message}`, 'error');
            this.analytics.errorCount++;
            this.trackEvent('synthesis_error', {
                error: error.message,
                textLength,
            });
        }
    }
    
    // Remaining methods will be added in next section...
    // Including: batch processing, progress tracking, reader mode, history loading, etc.
    
    // ═══════════════════════════════════════════════════════════════════════
    // Batch Processing - FOR LARGE TEXTS
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Process batch synthesis for large texts
     * @param {FormData} formData - Form data
     * @returns {Promise<Response>} Mock response with combined blob
     */
    async processBatchSynthesis(formData) {
        const text = formData.get('text');
        const chunks = this.splitTextIntoChunks(text, CONFIG.CHUNK_SIZE);
        const totalChunks = chunks.length;
        
        this.updateProgress(0, totalChunks, 'Initializing batch processing...');
        
        const audioChunks = [];
        
        for (let i = 0; i < chunks.length; i++) {
            this.updateProgress(i + 1, totalChunks, `Processing chunk ${i + 1}/${totalChunks}...`);
            
            const chunkFormData = new FormData();
            chunkFormData.append('text', chunks[i]);
            chunkFormData.append('voice', formData.get('voice'));
            chunkFormData.append('format', formData.get('format'));
            chunkFormData.append('sampleRate', formData.get('sampleRate'));
            chunkFormData.append('language', formData.get('language'));
            chunkFormData.append('primaryLanguage', formData.get('primaryLanguage') || '');
            
            try {
                const response = await fetch('/synthesize_premium', {
                    method: 'POST',
                    body: chunkFormData,
                    signal: this.resources.currentController.signal,
                });
                
                if (response.ok) {
                    const blob = await response.blob();
                    audioChunks.push(blob);
                    // Reset failure counter on success
                    this.health.consecutiveFailures = 0;
                } else {
                    // Log detailed error for debugging
                    const errorText = await response.text().catch(() => 'Unknown error');
                    console.error(`Chunk ${i + 1} failed (HTTP ${response.status}):`, errorText);
                    
                    // Check for authentication errors
                    if (response.status === 401 || errorText.includes('UNAUTHORIZED') || errorText.includes('401')) {
                        // Trigger health check to update UI
                        await this.checkHealth();
                        throw new Error('Authentication failed: Yandex API credentials not configured. Please restart app with: ./start_premium.sh');
                    }
                    
                    // Retry logic with exponential backoff
                    if (i < chunks.length && response.status >= 500) {
                        const retryDelay = Math.min(1000 * Math.pow(2, this.health.consecutiveFailures), 5000);
                        console.warn(`Server error, retrying after ${retryDelay}ms...`);
                        await new Promise(resolve => setTimeout(resolve, retryDelay));
                        this.health.consecutiveFailures++;
                    }
                }
                
                await new Promise(resolve => setTimeout(resolve, CONFIG.CHUNK_DELAY_MS));
                
            } catch (error) {
                if (error.name === 'AbortError') throw error;
                // Re-throw authentication errors
                if (error.message && error.message.includes('Authentication failed')) {
                    throw error;
                }
                console.warn(`Error processing chunk ${i + 1}:`, error);
            }
        }
        
        if (audioChunks.length === 0) {
            throw new Error('No chunks could be processed successfully. Check console for details or try restarting with ./start_premium.sh');
        }
        
        this.updateProgress(totalChunks, totalChunks, '🎵 Combining audio segments into final file...');
        await new Promise(resolve => setTimeout(resolve, 1000));
        
        const combinedBlob = new Blob(audioChunks, { type: audioChunks[0].type });
        
        // Return mock response object
        return {
            ok: true,
            blob: () => Promise.resolve(combinedBlob),
            headers: {
                get: (name) => {
                    if (name === 'content-disposition') {
                        const format = formData.get('format') || 'mp3';
                        const ext = format === 'oggopus' ? 'ogg' : format === 'lpcm' ? 'wav' : 'mp3';
                        const timestamp = new Date().toISOString().slice(0, 19).replace(/[:-]/g, '');
                        return `attachment; filename="AUTO_${timestamp}.${ext}"`;
                    }
                    return null;
                },
            },
        };
    }
    
    /**
     * Split text into chunks by sentences
     * @param {string} text - Text to split
     * @param {number} maxLength - Max chunk length
     * @returns {Array<string>} Text chunks
     */
    splitTextIntoChunks(text, maxLength = CONFIG.CHUNK_SIZE) {
        const chunks = [];
        const sentences = text.split(/[.!?]+/).filter(s => s.trim().length > 0);
        
        let currentChunk = '';
        
        for (const sentence of sentences) {
            const trimmedSentence = sentence.trim() + '.';
            
            if (currentChunk.length + trimmedSentence.length <= maxLength) {
                currentChunk += (currentChunk ? ' ' : '') + trimmedSentence;
            } else {
                if (currentChunk) chunks.push(currentChunk);
                
                if (trimmedSentence.length > maxLength) {
                    const words = trimmedSentence.split(' ');
                    let wordChunk = '';
                    
                    for (const word of words) {
                        if (wordChunk.length + word.length + 1 <= maxLength) {
                            wordChunk += (wordChunk ? ' ' : '') + word;
                        } else {
                            if (wordChunk) chunks.push(wordChunk);
                            wordChunk = word;
                        }
                    }
                    
                    currentChunk = wordChunk;
                } else {
                    currentChunk = trimmedSentence;
                }
            }
        }
        
        if (currentChunk) chunks.push(currentChunk);
        
        return chunks.filter(chunk => chunk.trim().length > 0);
    }
    
    // ═══════════════════════════════════════════════════════════════════════
    // Progress Tracking
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Show progress section
     * @param {number} textLength - Text length
     */
    showProgressSection(textLength) {
        const progressSection = DOM.progressSection();
        if (!progressSection) return;
        
        const estimatedChunks = Math.ceil(textLength / CONFIG.CHUNK_SIZE);
        
        const totalChunksEl = DOM.totalChunks();
        const currentChunkEl = DOM.currentChunk();
        const progressPercentEl = DOM.progressPercent();
        const estimatedTimeEl = DOM.estimatedTime();
        
        if (totalChunksEl) totalChunksEl.textContent = estimatedChunks;
        if (currentChunkEl) currentChunkEl.textContent = '0';
        if (progressPercentEl) progressPercentEl.textContent = '0%';
        
        const estimatedMinutes = Math.ceil(estimatedChunks * 5 / 60);
        if (estimatedTimeEl) {
            estimatedTimeEl.textContent = estimatedMinutes > 1 ? `~${estimatedMinutes} min` : '~1 min';
        }
        
        progressSection.classList.remove('hidden');
        progressSection.classList.add('animate-slide-in');
        progressSection.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
    
    /**
     * Hide progress section
     */
    hideProgressSection() {
        const progressSection = DOM.progressSection();
        if (progressSection) progressSection.classList.add('hidden');
    }
    
    /**
     * Update progress UI
     * @param {number} current - Current progress
     * @param {number} total - Total items
     * @param {string} status - Status message
     */
    updateProgress(current, total, status) {
        const progressFill = DOM.progressFill();
        const progressPercent = DOM.progressPercent();
        const progressText = DOM.progressText();
        const currentChunk = DOM.currentChunk();
        
        const percentage = Math.round((current / total) * 100);
        
        if (progressFill) progressFill.style.width = `${percentage}%`;
        if (currentChunk) currentChunk.textContent = current;
        
        if (percentage === 100) {
            if (progressText) progressText.textContent = '🎵 Combining audio segments into final file...';
            if (progressPercent) progressPercent.textContent = 'Finalizing...';
        } else {
            if (progressText) progressText.textContent = status;
            if (progressPercent) progressPercent.textContent = `${percentage}%`;
        }
    }
    
    // ═══════════════════════════════════════════════════════════════════════
    // Reader Mode
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Setup reader player after synthesis
     * @param {Object} data - Response data with segments
     */
    setupReaderPlayer(data) {
        const container = DOM.readerPlayerContainer();
        const preview = DOM.readerPreview();
        
        if (!container || !preview) return;
        
        preview.innerHTML = '';
        
        if (!this.resources.readerPlayer) {
            this.resources.readerPlayer = new HighlightPlayer(container, { wordLevel: true });
        }
        
        this.resources.readerPlayer.load(data.file_url, data.segments || [], data.alignment_map || null);
        setTimeout(() => this.resources.readerPlayer.play(), CONFIG.PLAYER_AUTOPLAY_DELAY_MS);
        
        const wordCount = (data.segments || []).reduce(
            (a, s) => a + s.text.trim().split(/\s+/).length,
            0
        );
        const enTerms = (data.segments || [])
            .filter(s => s.language === 'en-US')
            .reduce((a, s) => a + s.text.trim().split(/\s+/).length, 0);
        
        this._updateReaderStats(wordCount, enTerms, data.processing_time_ms);
        
        DOM.readerPanel()?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    
    /**
     * Update reader stats UI
     * @param {number} wordCount - Total word count
     * @param {number} enTerms - English word count
     * @param {number|null} processingMs - Processing time
     * @private
     */
    _updateReaderStats(wordCount, enTerms, processingMs) {
        const el = DOM.readerStats();
        if (!el) return;
        
        let html = `<span class="reader-stat-badge">${wordCount} слов</span>`;
        if (enTerms) {
            html += `<span class="reader-stat-badge en">🇺🇸 ${enTerms} EN</span>`;
        }
        if (processingMs) {
            html += `<span class="reader-stat-badge">${(processingMs / 1000).toFixed(1)}с</span>`;
        }
        el.innerHTML = html;
    }
    
    /**
     * Convert text to smart spans with language detection
     * @param {string} text - Input text
     * @returns {Object} { html, wordCount, enTerms }
     * @static
     */
    static textToSmartSpans(text) {
        const isMostlyLatin = (word) => {
            const lat = (word.match(/[a-zA-Z]/g) || []).length;
            const cyr = (word.match(/[а-яёА-ЯЁ]/g) || []).length;
            return lat > 0 && lat >= cyr;
        };
        
        const stripPunct = (s) => s
            .replace(/^[«"'([\-–—]+/g, '')
            .replace(/[»"'.!?,;:)\]–—]+$/g, '');
        
        const tokenizePara = (paragraph) => {
            const tokenPattern = /(\s+|[«""][^»""]+[»""]|[\p{L}\p{N}]+(?:[-–—'][\p{L}\p{N}]+)*|[^\s\p{L}\p{N}])/gu;
            return paragraph.match(tokenPattern) || [];
        };
        
        const paragraphs = text.split(/\n\s*\n|\n/).filter(p => p.trim());
        let wordIdx = 0;
        let enTerms = 0;
        let html = '';
        
        for (const para of paragraphs) {
            if (!para.trim()) continue;
            html += '<p class="rm-para">';
            
            const tokens = tokenizePara(para.trim());
            for (const token of tokens) {
                if (/^\s+$/.test(token) || !token) {
                    html += token;
                    continue;
                }
                
                const core = stripPunct(token);
                if (!core || !/[a-zA-Zа-яёА-ЯЁ]/.test(core)) {
                    html += token;
                    continue;
                }
                
                const langClass = isMostlyLatin(core) ? 'lang-en' : 'lang-ru';
                if (langClass === 'lang-en') enTerms++;
                
                const id = `rm-w-${wordIdx}`;
                const safe = Utils.escapeHtml(token);
                html += `<span class="rm-word ${langClass}" id="${id}" data-idx="${wordIdx}">${safe}</span>`;
                wordIdx++;
            }
            
            html += '</p>';
        }
        
        return { html, wordCount: wordIdx, enTerms };
    }
    
    // ═══════════════════════════════════════════════════════════════════════
    // Audio Player
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Setup audio player
     * @param {string} audioUrl - Object URL
     * @param {string} filename - File name
     * @param {number} fileSize - File size in bytes
     */
    setupAudioPlayer(audioUrl, filename, fileSize) {
        const audioSection = DOM.audioSection();
        const audioPlayer = DOM.audioPlayer();
        const fileNameSpan = DOM.audioFileName();
        const fileSizeSpan = DOM.audioFileSize();
        const downloadBtn = DOM.audioDownloadBtn();
        
        if (!audioSection || !audioPlayer) return;
        
        audioPlayer.src = audioUrl;
        audioPlayer.load();
        
        if (fileNameSpan) fileNameSpan.textContent = filename;
        if (fileSizeSpan) fileSizeSpan.textContent = Utils.formatSize(fileSize);
        if (downloadBtn) {
            downloadBtn.href = audioUrl;
            downloadBtn.download = filename;
        }
        
        audioSection?.classList.remove('hidden');
        audioSection?.classList.add('block', 'animate-fade-in');
        setTimeout(() => {
            audioSection?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }, 100);
        
        audioPlayer.play().catch(e => console.log('Auto-play blocked:', e));
    }
    
    /**
     * Play file from history
     * @param {string} filename - File name
     */
    playFile(filename) {
        const audioPlayer = DOM.audioPlayer();
        const audioSection = DOM.audioSection();
        
        if (!audioPlayer || !audioSection) return;
        
        audioPlayer.src = `/audio/${filename}`;
        audioPlayer.load();
        audioSection.classList.remove('hidden');
        audioSection.classList.add('block', 'animate-slide-in');
        audioSection.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        
        const fileNameSpan = DOM.audioFileName();
        if (fileNameSpan) fileNameSpan.textContent = filename;
        
        audioPlayer.play().catch(e => console.log('Playback error:', e));
    }
    
    // ═══════════════════════════════════════════════════════════════════════
    // UI State Management
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Start processing state
     */
    startProcessing() {
        this.state.isProcessing = true;
        const btn = DOM.synthesisBtn();
        
        if (!btn) return;
        
        btn.disabled = true;
        btn.classList.add('processing');
        btn.innerHTML = `
            <span class="skeleton skeleton-line sm" style="width:22px;height:22px;border-radius:999px;"></span>
            <span class="skeleton skeleton-line md" style="width:120px;height:12px;"></span>
            Processing...
        `;
        
        this.showStatus('🎙️ Synthesizing speech, please wait...', 'info');
    }
    
    /**
     * Stop processing state
     */
    stopProcessing() {
        this.state.isProcessing = false;
        const btn = DOM.synthesisBtn();
        
        if (!btn) return;
        
        btn.disabled = false;
        btn.classList.remove('processing');
        btn.innerHTML = `
            <i class="fas fa-play"></i>
            Synthesize Speech
        `;
        this.resources.currentController = null;
    }

    /**
     * Render skeleton placeholders
     * @param {HTMLElement|null} container - Target container
     * @param {'list'|'stats'} variant - Skeleton variant
     * @param {number} count - Number of placeholder rows
     */
    showSkeleton(container, variant = 'list', count = 3) {
        if (!container) return;
        if (variant === 'stats') {
            container.innerHTML = `
                <div class="stats-grid">
                    ${Array.from({ length: count }, () => `
                        <div class="skeleton-card">
                            <div class="skeleton skeleton-line sm"></div>
                            <div class="skeleton skeleton-line md"></div>
                            <div class="skeleton skeleton-line sm"></div>
                        </div>
                    `).join('')}
                </div>
            `;
            return;
        }

        container.innerHTML = Array.from({ length: count }, () => `
            <div class="skeleton-card" style="margin-bottom:0.65rem;">
                <div class="skeleton skeleton-line lg"></div>
                <div class="skeleton skeleton-line md"></div>
                <div class="skeleton skeleton-line sm"></div>
            </div>
        `).join('');
    }
    
    /**
     * Show status message
     * @param {string} message - Message text
     * @param {string} type - Message type (success|error|warning|info)
     */
    showStatus(message, type) {
        const statusEl = DOM.statusMessage();
        const toastContainer = DOM.toastContainer();

        if (statusEl) {
            statusEl.className = `status-message status-${type}`;
            statusEl.innerHTML = message;
            statusEl.style.display = 'none';
        }

        if (!toastContainer) return;

        const iconMap = {
            success: 'fa-circle-check',
            error: 'fa-circle-xmark',
            warning: 'fa-triangle-exclamation',
            info: 'fa-circle-info',
        };

        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.setAttribute('role', type === 'error' ? 'alert' : 'status');
        toast.innerHTML = `
            <i class="fas ${iconMap[type] || iconMap.info} toast-icon"></i>
            <div class="toast-content">${message}</div>
        `;
        toastContainer.appendChild(toast);

        const cleanup = () => {
            toast.classList.add('hide');
            setTimeout(() => toast.remove(), 220);
        };

        const timeout = (type === 'error' || type === 'warning')
            ? CONFIG.STATUS_AUTO_HIDE_MS + 1200
            : CONFIG.TOAST_AUTO_HIDE_MS;
        setTimeout(cleanup, timeout);

        while (toastContainer.children.length > 4) {
            toastContainer.firstElementChild?.remove();
        }
    }
    
    // ═══════════════════════════════════════════════════════════════════════
    // History & Statistics Loading
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Load file history
     */
    async loadFileHistory() {
        const filesList = DOM.filesList();
        this.showSkeleton(filesList, 'list', 3);

        try {
            const response = await fetch('/files');
            const files = await response.json();

            if (!filesList) return;
            
            if (files.length === 0) {
                filesList.innerHTML = Templates.emptyState('fa-file-audio', 'No files generated yet');
                return;
            }
            
            filesList.innerHTML = files.map(file => `
                <div class="file-item">
                    <div class="file-info">
                        <div class="file-icon"><i class="fas fa-file-audio"></i></div>
                        <div class="file-details">
                            <h4>${Utils.escapeHtml(file.name)}</h4>
                            <div class="file-meta">${file.size} • ${file.time}</div>
                        </div>
                    </div>
                    <div class="file-actions">
                        <button class="action-btn play-btn" onclick="app.playFile('${Utils.escapeHtml(file.name).replace(/'/g, "\\'")}')">
                            <i class="fas fa-play"></i> Play
                        </button>
                        <a href="/audio/${Utils.escapeHtml(file.name)}" download class="action-btn download-btn">
                            <i class="fas fa-download"></i> Download
                        </a>
                    </div>
                </div>
            `).join('');
            
        } catch (error) {
            console.error('Error loading file history:', error);
            if (filesList) {
                filesList.innerHTML = Templates.emptyState('fa-triangle-exclamation', 'Не удалось загрузить список файлов');
            }
        }
    }
    
    /**
     * Load user history from database
     */
    async loadMyHistory() {
        const el = DOM.myHistoryList();
        this.showSkeleton(el, 'list', 2);

        try {
            const response = await fetch('/api/history', { credentials: 'include' });
            const data = await response.json();
            const files = data.files || [];
            
            if (!el) return;
            
            if (files.length === 0) {
                el.innerHTML = Templates.emptyState(
                    'fa-folder-open',
                    'История по этой сессии пуста. Выполните синтез — запись появится здесь.'
                );
                return;
            }
            
            el.innerHTML = files.map(f => Templates.fileHistoryItem(f)).join('');
            
        } catch (error) {
            console.error('Error loading my history:', error);
            const el = DOM.myHistoryList();
            if (el) {
                el.innerHTML = `<div style="text-align: center; color: var(--text-secondary); padding: 1rem;">Не удалось загрузить историю.</div>`;
            }
        }
    }
    
    /**
     * Load user statistics
     */
    async loadUserStats() {
        const el = DOM.userStats();
        this.showSkeleton(el, 'stats', 5);

        try {
            const response = await fetch('/api/stats', { credentials: 'include' });
            const data = await response.json();
            const stats = data.stats || {};
            
            if (!el) return;
            
            const total = stats.total_syntheses || 0;
            const ok = stats.successful || 0;
            const fail = stats.failed || 0;
            const avgMs = stats.avg_time_ms || 0;
            const chars = stats.total_characters || 0;
            
            el.innerHTML = `
                <div class="stats-grid">
                    ${Templates.statCard('fa-wave-square', total, 'Синтезов')}
                    ${Templates.statCard('fa-check-circle', ok, 'Успешно', ok > 0 ? 'var(--success)' : '')}
                    ${Templates.statCard('fa-times-circle', fail, 'Ошибок', fail > 0 ? 'var(--danger)' : '')}
                    ${Templates.statCard('fa-clock', avgMs ? avgMs + ' мс' : '—', 'Ср. время')}
                    ${Templates.statCard('fa-font', chars > 999 ? (chars / 1000).toFixed(1) + 'K' : chars, 'Символов')}
                </div>
            `;
        } catch (error) {
            console.error('Error loading user stats:', error);
            const el = DOM.userStats();
            if (el) {
                el.innerHTML = `<div style="color: var(--text-secondary);">Не удалось загрузить статистику.</div>`;
            }
        }
    }
    
    /**
     * Clean up old files
     * @param {number} days - Days threshold
     */
    async cleanupFiles(days = 7) {
        if (!confirm(`Удалить все файлы старше ${days} дней?`)) return;
        
        try {
            const response = await fetch(`/files/cleanup?days=${days}`, { method: 'DELETE' });
            const result = await response.json();
            
            if (result.status === 'success') {
                this.showStatus(result.message, 'success');
                setTimeout(() => this.loadFileHistory(), 500);
            } else {
                this.showStatus('Ошибка при очистке файлов', 'error');
            }
        } catch (error) {
            console.error('Error cleaning up files:', error);
            this.showStatus('Ошибка при очистке файлов', 'error');
        }
    }
    
    /**
     * Delete all files
     */
    async deleteAllFiles() {
        if (!confirm('⚠️ ВНИМАНИЕ! Вы уверены, что хотите удалить ВСЕ аудио файлы? Это действие нельзя отменить!')) {
            return;
        }
        
        try {
            const response = await fetch('/files/all', { method: 'DELETE' });
            const result = await response.json();
            
            if (result.status === 'success') {
                this.showStatus(result.message, 'success');
                setTimeout(() => this.loadFileHistory(), 500);
            } else {
                this.showStatus('Ошибка при удалении файлов', 'error');
            }
        } catch (error) {
            console.error('Error deleting all files:', error);
            this.showStatus('Ошибка при удалении файлов', 'error');
        }
    }
    
    // ═══════════════════════════════════════════════════════════════════════
    // API Error Handling - CENTRALIZED
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Get user-friendly error message
     * @param {string} code - Error code
     * @param {string} fallbackMessage - Fallback message
     * @returns {string} Error message
     */
    getApiErrorMessage(code, fallbackMessage) {
        const codeMap = {
            VALIDATION_ERROR: 'Проверьте параметры запроса и текст.',
            YANDEX_AUTH: 'Ошибка авторизации Yandex. Проверьте service_account_key.json и права SpeechKit.',
            YANDEX_RATE_LIMIT: 'Превышен лимит запросов Yandex. Попробуйте чуть позже.',
            YANDEX_UNAVAILABLE: 'Yandex временно недоступен. Повторите попытку через минуту.',
            YANDEX_UPSTREAM: 'Ошибка на стороне Yandex. Повторите попытку позже.',
            YANDEX_TIMEOUT: 'Yandex долго отвечает. Уменьшите текст или повторите позже.',
            SYNTHESIS_INTERNAL: 'Внутренняя ошибка синтеза. Повторите попытку.',
            SYNTHESIS_ERROR: 'Не удалось выполнить синтез. Проверьте параметры и повторите попытку.',
        };
        
        return (code && codeMap[code]) ? codeMap[code] : (fallbackMessage || 'Неизвестная ошибка при синтезе.');
    }
    
    /**
     * Parse API error response
     * @param {Response} response - Fetch response
     * @returns {Promise<Error>} Error object
     */
    async parseApiError(response) {
        const payload = await response.json().catch(() => ({}));
        const detail = payload?.detail;
        
        if (detail && typeof detail === 'object') {
            const message = this.getApiErrorMessage(detail.code, detail.message);
            return new Error(message);
        }
        
        if (typeof detail === 'string') {
            return new Error(detail);
        }
        
        return new Error(`HTTP ${response.status}: ${response.statusText}`);
    }
    
    // ═══════════════════════════════════════════════════════════════════════
    // PWA & Service Worker
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Register service worker for PWA
     */
    async registerServiceWorker() {
        if (!('serviceWorker' in navigator)) return;
        
        try {
            await navigator.serviceWorker.register('/sw.js', { scope: '/' });
            this.trackEvent('pwa_sw_registered');
        } catch (error) {
            console.warn('Service worker registration failed:', error);
        }
    }
    
    /**
     * Setup connectivity status listeners
     */
    setupConnectivityStatus() {
        const handleStatus = () => {
            if (!navigator.onLine) {
                this.showStatus('📴 Offline mode: интерфейс и кэшированные аудиофайлы доступны без интернета.', 'warning');
            } else {
                this.showStatus('🟢 Online: синтез и облачные функции доступны.', 'success');
            }
        };
        
        window.addEventListener('online', handleStatus);
        window.addEventListener('offline', handleStatus);
    }
    
    // ═══════════════════════════════════════════════════════════════════════
    // Analytics - Privacy-Friendly
    // ═══════════════════════════════════════════════════════════════════════
    
    /**
     * Track event
     * @param {string} eventName - Event name
     * @param {Object} data - Event data
     */
    trackEvent(eventName, data = {}) {
        const event = {
            name: eventName,
            timestamp: Date.now(),
            sessionDuration: Date.now() - this.analytics.sessionStart,
            ...data,
        };
        
        this.analytics.events.push(event);
        
        // Log in dev mode
        if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
            console.log('📊 Analytics:', eventName, data);
        }
    }
    
    /**
     * Get analytics summary
     * @returns {Object} Analytics data
     */
    getAnalyticsSummary() {
        return {
            sessionDuration: Math.floor((Date.now() - this.analytics.sessionStart) / 1000),
            totalEvents: this.analytics.events.length,
            synthCount: this.analytics.synthCount,
            errorCount: this.analytics.errorCount,
            events: this.analytics.events,
        };
    }

    // ═══════════════════════════════════════════════════════════════════════
    // Health Monitoring
    // ═══════════════════════════════════════════════════════════════════════

    /**
     * Start health monitoring
     */
    startHealthMonitoring() {
        // Initial check
        this.checkHealth();
        
        // Periodic checks every 30 seconds
        this.health.checkInterval = setInterval(() => {
            this.checkHealth();
        }, 30000);
        
        console.log('🏥 Health monitoring started');
    }

    /**
     * Stop health monitoring
     */
    stopHealthMonitoring() {
        if (this.health.checkInterval) {
            clearInterval(this.health.checkInterval);
            this.health.checkInterval = null;
            console.log('🏥 Health monitoring stopped');
        }
    }

    /**
     * Check backend health
     */
    async checkHealth() {
        try {
            const response = await fetch('/health');
            const data = await response.json();
            
            this.health.lastCheck = Date.now();
            this.health.isHealthy = data.status === 'ok';
            this.health.authMethod = data.auth_method || 'unknown';
            this.health.consecutiveFailures = 0;
            
            this.updateHealthStatus();
        } catch (error) {
            console.warn('❌ Health check failed:', error);
            this.health.lastCheck = Date.now();
            this.health.isHealthy = false;
            this.health.consecutiveFailures++;
            
            this.updateHealthStatus();
        }
    }

    /**
     * Update health status UI indicator
     */
    updateHealthStatus() {
        let badge = document.getElementById('health-status-badge');
        
        // Create badge if doesn't exist
        if (!badge) {
            badge = document.createElement('div');
            badge.id = 'health-status-badge';
            badge.style.cssText = `
                position: fixed;
                top: 10px;
                right: 10px;
                padding: 6px 12px;
                border-radius: 4px;
                font-size: 12px;
                font-weight: 500;
                z-index: 9999;
                cursor: help;
                transition: all 0.3s ease;
            `;
            document.body.appendChild(badge);
        }
        
        // Update badge based on health status
        if (this.health.isHealthy) {
            badge.style.backgroundColor = '#10b981';
            badge.style.color = 'white';
            badge.textContent = '● API OK';
            badge.title = `Auth: ${this.health.authMethod}\nLast check: ${new Date(this.health.lastCheck).toLocaleTimeString()}`;
        } else if (this.health.consecutiveFailures >= 3) {
            badge.style.backgroundColor = '#ef4444';
            badge.style.color = 'white';
            badge.textContent = '● API Error';
            badge.title = `Health checks failing\nConsecutive failures: ${this.health.consecutiveFailures}\nLast check: ${new Date(this.health.lastCheck).toLocaleTimeString()}`;
        } else {
            badge.style.backgroundColor = '#f59e0b';
            badge.style.color = 'white';
            badge.textContent = '● API Degraded';
            badge.title = `Health check issues\nConsecutive failures: ${this.health.consecutiveFailures}\nLast check: ${new Date(this.health.lastCheck).toLocaleTimeString()}`;
        }
    }
}

// ═══════════════════════════════════════════════════════════════════════════
// Initialization & Global Event Handlers - Swiss Made
// ═══════════════════════════════════════════════════════════════════════════

/**
 * Initialize app when DOM is loaded
 */
document.addEventListener('DOMContentLoaded', () => {
    window.app = new PremiumTTSApp();
});

/**
 * Warn before navigation if processing
 */
window.addEventListener('beforeunload', (e) => {
    if (window.app?.state.isProcessing) {
        e.preventDefault();
        e.returnValue = 'Speech synthesis in progress. Are you sure you want to leave?';
    }
});

/**
 * Keyboard shortcuts
 */
document.addEventListener('keydown', (e) => {
    if (!window.app) return;

    // Ctrl/Cmd + Shift + Enter to build reader HTML without synthesis
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key === 'Enter') {
        e.preventDefault();
        window.app.processPlainTextToReader();
        return;
    }
    
    // Ctrl/Cmd + Enter to synthesize
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault();
        if (!window.app.state.isProcessing) {
            DOM.synthesisBtn()?.click();
        }
    }
    
    // Escape to cancel
    if (e.key === 'Escape' && window.app.state.isProcessing && window.app.resources.currentController) {
        window.app.resources.currentController.abort();
    }
});


