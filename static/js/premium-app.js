class PremiumTTSApp {
    constructor() {
        this.appName = 'MAgNOlia TTS';
        this.currentLanguage = 'ru-RU';
        this.selectedVoice =null;
        this.selectedVoiceRu = null;
        this.selectedVoiceEn = null;
        this.mixedLanguageMode = false;
        this.isProcessing = false;
        this.currentController = null;
        this.currentPreviewAudio = null;
        this.currentPreviewBtn = null;
        this.readerModeActive = false;
        this.readerPlayer = null;
        
        // Simple analytics
        this.analytics = {
            sessionStart: Date.now(),
            events: [],
            synthCount: 0,
            errorCount: 0
        };
        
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
        
        this.init();
    }
    
    init() {
        this.setupEventListeners();
        this.updateVoiceGrid();
        this.loadFileHistory();
        this.loadMyHistory();
        this.loadUserStats();
        this.setupCharCounter();
        this.registerServiceWorker();
        this.setupConnectivityStatus();
    }

    async registerServiceWorker() {
        if (!('serviceWorker' in navigator)) return;

        try {
            await navigator.serviceWorker.register('/sw.js', { scope: '/' });
            this.trackEvent('pwa_sw_registered');
        } catch (error) {
            console.warn('Service worker registration failed:', error);
        }
    }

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

        if (code && codeMap[code]) {
            return codeMap[code];
        }
        return fallbackMessage || 'Неизвестная ошибка при синтезе.';
    }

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
    
    setupEventListeners() {
        // Language toggle
        document.querySelectorAll('.language-option').forEach(btn => {
            btn.addEventListener('click', (e) => this.switchLanguage(e.target.dataset.lang));
        });
        
        // Mixed language toggle
        const mixToggle = document.getElementById('mixToggle');
        mixToggle.addEventListener('click', () => this.toggleMixedLanguage());
        
        // Form submission
        document.getElementById('ttsForm').addEventListener('submit', (e) => this.handleSubmit(e));
        
        // Text area: character counter + live reader preview refresh
        document.getElementById('text').addEventListener('input', () => {
            this.updateCharCounter();
            if (this.readerModeActive) {
                const text = document.getElementById('text').value.trim();
                if (text) {
                    const { html, wordCount, enTerms } = PremiumTTSApp.textToSmartSpans(text);
                    document.getElementById('readerPreview').innerHTML = html;
                    document.getElementById('readerPlayerContainer').innerHTML = '';
                    if (this.readerPlayer) { this.readerPlayer.destroy(); this.readerPlayer = null; }
                    this._updateReaderStats(wordCount, enTerms, null);
                }
            }
        });
        
        // File upload
        document.getElementById('uploadBtn').addEventListener('click', () => {
            document.getElementById('textFile').click();
        });
        
        document.getElementById('textFile').addEventListener('change', (e) => {
            this.handleFileUpload(e);
        });
        
        // Output type radio buttons
        document.querySelectorAll('input[name="outputType"]').forEach(radio => {
            radio.addEventListener('change', () => this.updateOutputTypePreview());
        });
    }
    
    switchLanguage(lang) {
        this.currentLanguage = lang;
        
        // Track language change
        this.trackEvent('language_change', { language: lang });
        
        // Update UI
        document.querySelectorAll('.language-option').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.lang === lang);
        });
        
        // Update voice grid
        this.updateVoiceGrid();
        
        // Update placeholder
        const textArea = document.getElementById('text');
        if (lang === 'ru-RU') {
            textArea.placeholder = 'Введите текст для синтеза речи... You can also mix English and Russian text!';
        } else {
            textArea.placeholder = 'Enter text for speech synthesis... Вы также можете смешивать английский и русский текст!';
        }
    }
    
    toggleMixedLanguage() {
        this.mixedLanguageMode = !this.mixedLanguageMode;
        const toggle = document.getElementById('mixToggle');
        toggle.classList.toggle('active', this.mixedLanguageMode);
        
        // Show/hide voice selection sections
        const singleSection = document.getElementById('singleVoiceSection');
        const dualSection = document.getElementById('dualVoiceSection');
        
        if (this.mixedLanguageMode) {
            singleSection.style.display = 'none';
            dualSection.style.display = 'block';
            this.updateDualVoiceGrids();
            this.showStatus('🇷🇺🇺🇸 Mixed language: выберите голос для русского и для английского — нативные акценты.', 'success');
        } else {
            singleSection.style.display = 'block';
            dualSection.style.display = 'none';
            this.updateVoiceGrid();
            this.showStatus('Single language mode enabled', 'info');
        }
    }
    
    updateVoiceGrid() {
        const grid = document.getElementById('voiceGrid');
        const allVoices = this.voices[this.currentLanguage] || [];
        
        if (allVoices.length === 0) {
            grid.innerHTML = '<div style="text-align: center; padding: 2rem; color: var(--text-secondary);">Нет доступных голосов</div>';
            return;
        }
        
        const lang = this.currentLanguage;
        grid.innerHTML = allVoices.map(voice => `
            <div class="voice-card" data-voice="${voice.id}" onclick="app.selectVoice('${voice.id}')">
                <div class="voice-avatar" style="background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);">${voice.emoji}</div>
                <div class="voice-name">${voice.name}</div>
                <span class="voice-badge ${voice.gender === 'male' ? 'male' : ''}">${voice.gender === 'female' ? '♀' : '♂'} ${voice.category}</span>
                <div class="voice-desc">${voice.description}</div>
                <button class="voice-preview-btn" onclick="event.stopPropagation(); app.playVoicePreview('${voice.id}', '${lang}');" title="Прослушать">
                    <i class="fas fa-play"></i>
                </button>
            </div>
        `).join('');
        
        if (!this.selectedVoice || !allVoices.find(v => v.id === this.selectedVoice)) {
            this.selectVoice(allVoices[0].id);
        }
    }
    
    selectVoice(voiceId) {
        this.selectedVoice = voiceId;
        
        // Update UI
        document.querySelectorAll('#voiceGrid .voice-card').forEach(card => {
            card.classList.toggle('selected', card.dataset.voice === voiceId);
        });
    }
    
    selectVoiceRu(voiceId) {
        this.selectedVoiceRu = voiceId;
        document.querySelectorAll('#voiceGridRu .voice-card').forEach(card => {
            card.classList.toggle('selected', card.dataset.voice === voiceId);
        });
    }
    
    selectVoiceEn(voiceId) {
        this.selectedVoiceEn = voiceId;
        document.querySelectorAll('#voiceGridEn .voice-card').forEach(card => {
            card.classList.toggle('selected', card.dataset.voice === voiceId);
        });
    }
    
    updateDualVoiceGrids() {
        const gridRu = document.getElementById('voiceGridRu');
        const gridEn = document.getElementById('voiceGridEn');
        const ru = this.voices['ru-RU'] || [];
        const en = this.voices['en-US'] || [];
        
        const render = (list, click, color, lang) => list.map(v => `
            <div class="voice-card" data-voice="${v.id}" onclick="app.${click}('${v.id}')">
                <div class="voice-avatar" style="background: ${color};">${v.emoji}</div>
                <div class="voice-name">${v.name}</div>
                <span class="voice-badge ${v.gender === 'male' ? 'male' : ''}">${v.gender === 'female' ? '♀' : '♂'} ${v.category}</span>
                <div class="voice-desc">${v.description}</div>
                <button class="voice-preview-btn" onclick="event.stopPropagation(); app.playVoicePreview('${v.id}', '${lang}');" title="Прослушать">
                    <i class="fas fa-play"></i>
                </button>
            </div>
        `).join('');
        
        gridRu.innerHTML = ru.length ? render(ru, 'selectVoiceRu', 'linear-gradient(135deg, #a855f7 0%, #ec4899 100%)', 'ru-RU') : '<div style="text-align: center; padding: 1.5rem; color: var(--text-secondary);">Нет голосов</div>';
        gridEn.innerHTML = en.length ? render(en, 'selectVoiceEn', 'linear-gradient(135deg, #3b82f6 0%, #06b6d4 100%)', 'en-US') : '<div style="text-align: center; padding: 1.5rem; color: var(--text-secondary);">Нет голосов</div>';
        
        if (ru.length && (!this.selectedVoiceRu || !ru.find(v => v.id === this.selectedVoiceRu))) {
            const def = ru.find(v => v.id === 'oksana') || ru[0];
            this.selectVoiceRu(def.id);
        }
        if (en.length && (!this.selectedVoiceEn || !en.find(v => v.id === this.selectedVoiceEn))) {
            const def = en.find(v => v.id === 'john') || en[0];
            this.selectVoiceEn(def.id);
        }
    }
    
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
        
        // If already playing this preview, stop it
        if (this.currentPreviewAudio && !this.currentPreviewAudio.paused) {
            this.currentPreviewAudio.pause();
            this.currentPreviewAudio.currentTime = 0;
            if (this.currentPreviewBtn) {
                this.currentPreviewBtn.classList.remove('playing');
                this.currentPreviewBtn.innerHTML = '<i class="fas fa-play"></i>';
            }
            // If clicking the same button, just stop
            if (this.currentPreviewBtn === btn) {
                this.currentPreviewBtn = null;
                this.currentPreviewAudio = null;
                return;
            }
        }
        
        // Show loading state
        btn.classList.add('loading');
        btn.innerHTML = '<i class="fas fa-circle-notch fa-spin"></i>';
        
        try {
            // Fetch preview audio (language: ru-RU or en-US)
            const langParam = (language === 'ru-RU' || language === 'en-US') ? language : 'ru-RU';
            const response = await fetch(`/api/voice-preview/${voiceId}?language=${encodeURIComponent(langParam)}`);
            
            if (!response.ok) {
                throw new Error('Failed to generate preview');
            }
            
            // Create audio blob URL
            const blob = await response.blob();
            const audioUrl = URL.createObjectURL(blob);
            
            // Create and play audio
            const audio = new Audio(audioUrl);
            this.currentPreviewAudio = audio;
            this.currentPreviewBtn = btn;
            
            // Update button to playing state
            btn.classList.remove('loading');
            btn.classList.add('playing');
            btn.innerHTML = '<i class="fas fa-stop"></i>';
            
            // Handle audio end
            audio.onended = () => {
                btn.classList.remove('playing');
                btn.innerHTML = '<i class="fas fa-play"></i>';
                URL.revokeObjectURL(audioUrl);
                this.currentPreviewBtn = null;
                this.currentPreviewAudio = null;
            };
            
            // Play the preview
            await audio.play();
            
        } catch (error) {
            console.error('Preview error:', error);
            btn.classList.remove('loading', 'playing');
            btn.innerHTML = '<i class="fas fa-exclamation-triangle"></i>';
            setTimeout(() => {
                btn.innerHTML = '<i class="fas fa-play"></i>';
            }, 2000);
        }
    }
    
    updateOutputTypePreview() {
        const outputType = document.querySelector('input[name="outputType"]:checked')?.value || 'combined';
        const text = document.getElementById('text').value;
        const estimatedChunks = Math.ceil(text.length / 4000) || 1;
        
        // Show preview information
        if (outputType === 'separate' && estimatedChunks > 1) {
            this.showStatus(`📂 Separate mode: Will create ${estimatedChunks} individual files + 1 combined file (${estimatedChunks + 1} total)`, 'info');
        } else if (outputType === 'combined') {
            this.showStatus(`🎵 Combined mode: Will create 1 unified audio file`, 'info');
        }
        
        // Auto-hide preview after 3 seconds
        setTimeout(() => {
            const statusMessage = document.getElementById('statusMessage');
            if (statusMessage.textContent.includes('mode:')) {
                statusMessage.style.display = 'none';
            }
        }, 3000);
    }
    
    setupCharCounter() {
        this.updateCharCounter();
    }
    
    updateCharCounter() {
        const text = document.getElementById('text').value;
        const counter = document.getElementById('charCount');
        const lengthBar = document.getElementById('lengthBar');
        const maxChars = 50000;
        
        counter.textContent = text.length;
        
        // Update progress bar
        const percentage = Math.min((text.length / maxChars) * 100, 100);
        lengthBar.style.width = `${percentage}%`;
        
        // Change color based on length
        if (text.length > 40000) {
            counter.style.color = 'var(--danger)';
        } else if (text.length > 20000) {
            counter.style.color = 'var(--warning)';
        } else {
            counter.style.color = 'var(--text-secondary)';
        }
        
        // Show different max chars based on length
        const maxCharsSpan = document.getElementById('maxChars');
        if (text.length > 30000) {
            maxCharsSpan.textContent = '50000 (Large Document Mode)';
        } else if (text.length > 10000) {
            maxCharsSpan.textContent = '50000 (Article Mode)';
        } else {
            maxCharsSpan.textContent = '50000';
        }
    }
    
    async handleFileUpload(event) {
        const file = event.target.files[0];
        if (!file) return;
        
        // Check file size (max 10MB)
        if (file.size > 10 * 1024 * 1024) {
            this.showStatus('File too large. Maximum size is 10MB.', 'error');
            return;
        }
        
        this.showStatus('📁 Loading file...', 'info');
        
        try {
            const text = await this.readFileAsText(file);
            const textarea = document.getElementById('text');
            
            if (text.length > 50000) {
                const truncated = text.substring(0, 50000);
                textarea.value = truncated;
                this.showStatus(`⚠️ File truncated to 50,000 characters. Original: ${text.length} chars`, 'warning');
            } else {
                textarea.value = text;
                this.showStatus(`✅ File loaded successfully! ${text.length} characters`, 'success');
            }
            
            this.updateCharCounter();
            
            // Auto-detect mixed language for large texts
            if (this.detectLanguageMix(text) && !this.mixedLanguageMode) {
                this.toggleMixedLanguage();
                this.showStatus('🌐 Mixed language detected and enabled automatically', 'info');
            }
            
        } catch (error) {
            this.showStatus(`❌ Error loading file: ${error.message}`, 'error');
        }
        
        // Clear file input
        event.target.value = '';
    }
    
    readFileAsText(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = (e) => resolve(e.target.result);
            reader.onerror = (e) => reject(new Error('Failed to read file'));
            reader.readAsText(file, 'utf-8');
        });
    }
    
    async handleSubmit(e) {
        e.preventDefault();
        
        if (this.isProcessing) return;
        
        const text = document.getElementById('text').value.trim();
        if (!text) {
            this.showStatus('Please enter text to synthesize', 'error');
            return;
        }
        
        if (text.length > 50000) {
            this.showStatus('Text is too long (max 50,000 characters)', 'error');
            return;
        }
        
        // Check voice selection based on mode
        if (!this.mixedLanguageMode && !this.selectedVoice) {
            this.showStatus('Please select a voice', 'error');
            return;
        }
        if (this.mixedLanguageMode && (!this.selectedVoiceRu || !this.selectedVoiceEn)) {
            this.showStatus('Выберите голос для русского и для английского', 'error');
            return;
        }
        
        // Check if it's a large text (>10k chars) and show progress
        const isLargeText = text.length > 10000;
        
        if (isLargeText) {
            this.showProgressSection(text.length);
        }
        
        this.startProcessing();
        
        // Track synthesis start
        this.trackEvent('synthesis_start', {
            textLength: text.length,
            language: this.currentLanguage,
            mixedMode: this.mixedLanguageMode,
            isLargeText: isLargeText
        });
        
        try {
            const formData = new FormData();
            formData.append('text', text);
            if (this.mixedLanguageMode) {
                if (!this.selectedVoiceRu || !this.selectedVoiceEn) {
                    this.showStatus('Выберите голос для русского и для английского', 'error');
                    return;
                }
                formData.append('voice', this.selectedVoiceRu);
                formData.append('voiceRu', this.selectedVoiceRu);
                formData.append('voiceEn', this.selectedVoiceEn);
            } else {
                if (!this.selectedVoice) {
                    this.showStatus('Please select a voice', 'error');
                    return;
                }
                formData.append('voice', this.selectedVoice);
            }
            formData.append('format', document.getElementById('format').value);
            formData.append('sampleRate', document.getElementById('sampleRate').value);
            
            // Advanced voice parameters for quality improvement
            const speed = document.getElementById('speed')?.value || '1.0';
            const emotion = document.getElementById('emotion')?.value || 'neutral';
            formData.append('speed', speed);
            formData.append('emotion', emotion);
            
            // File name is now auto-generated, no need to send it
            formData.append('fileName', '');  // Deprecated parameter
            
            // Handle mixed language
            if (this.mixedLanguageMode) {
                formData.append('language', 'mixed');
                formData.append('primaryLanguage', this.currentLanguage);
            } else {
                formData.append('language', this.currentLanguage);
            }
            
            // Add output type
            const outputType = document.querySelector('input[name="outputType"]:checked')?.value || 'combined';
            formData.append('outputType', outputType);
            
            this.currentController = new AbortController();
            
            // ── Reader Mode: use /synthesize_v2 to get word timings ────────
            if (this.readerModeActive) {
                const r = await fetch('/synthesize_v2', {
                    method: 'POST',
                    body: formData,
                    signal: this.currentController.signal,
                });
                if (!r.ok) {
                    throw await this.parseApiError(r);
                }
                const data = await r.json();
                this.setupReaderPlayer(data);
                this.showStatus(
                    `✅ Режим чтения: ${data.segments.length} сегментов · ${
                        data.segments.reduce((a, s) => a + s.text.trim().split(/\s+/).length, 0)
                    } слов`,
                    'success'
                );
                this.analytics.synthCount++;
                this.trackEvent('synthesis_reader', {
                    textLength: text.length,
                    segments: data.segments.length,
                });
                setTimeout(() => {
                    this.loadFileHistory();
                    this.loadMyHistory();
                    this.loadUserStats();
                }, 1000);
                return; // reader path handled, skip the binary blob path below
            }
            // ───────────────────────────────────────────────────────────────

            let response;
            if (isLargeText) {
                // Use batch processing endpoint for large texts
                response = await this.processBatchSynthesis(formData);
            } else {
                response = await fetch('/synthesize_premium', {
                    method: 'POST',
                    body: formData,
                    signal: this.currentController.signal
                });
            }

            if (!response.ok) {
                throw await this.parseApiError(response);
            }
            
            // Get filename and processing info from headers
            const contentDisposition = response.headers.get('content-disposition');
            const outputTypeUsed = response.headers.get('x-output-type') || 'combined';
            const savedFilesCount = parseInt(response.headers.get('x-saved-files-count')) || 1;
            const totalChunks = parseInt(response.headers.get('x-total-chunks')) || 1;
            
            let filename = 'audio_file';
            if (contentDisposition) {
                const match = contentDisposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
                if (match && match[1]) {
                    filename = match[1].replace(/['"]/g, '');
                }
            }
            
            // Create blob and setup audio
            const blob = await response.blob();
            const audioUrl = URL.createObjectURL(blob);
            
            this.setupAudioPlayer(audioUrl, filename, blob.size);
            
            // Show appropriate success message based on output type
            let successMessage = '✅ Speech synthesis completed!';
            if (outputTypeUsed === 'separate' && savedFilesCount > 1) {
                const separateFilesCount = savedFilesCount - 1;
                successMessage += `<br>📂 <strong>Files created:</strong><br>`;
                successMessage += `&nbsp;&nbsp;• ${separateFilesCount} separate parts<br>`;
                successMessage += `&nbsp;&nbsp;• 1 combined file<br>`;
                successMessage += `📄 <strong>Main file:</strong> ${filename}<br>`;
                successMessage += `📊 Size: ${(blob.size / 1024 / 1024).toFixed(1)} MB`;
            } else {
                successMessage += `<br>🎵 <strong>File:</strong> ${filename}<br>`;
                successMessage += `📊 Size: ${(blob.size / 1024 / 1024).toFixed(1)} MB`;
            }
            
            this.showStatus(successMessage, 'success');
            
            // Track successful synthesis
            this.analytics.synthCount++;
            this.trackEvent('synthesis_success', {
                textLength: text.length,
                fileSize: blob.size,
                outputType: outputTypeUsed,
                filesCount: savedFilesCount
            });
            
            // Refresh file history, my history (DB), and stats
            setTimeout(() => {
                this.loadFileHistory();
                this.loadMyHistory();
                this.loadUserStats();
            }, 1000);
            
        } catch (error) {
            if (error.name === 'AbortError') {
                this.showStatus('Synthesis cancelled', 'warning');
                this.trackEvent('synthesis_cancelled');
            } else {
                this.showStatus(`❌ ${error.message}`, 'error');
                
                this.analytics.errorCount++;
                this.trackEvent('synthesis_error', {
                    error: error.message,
                    textLength: text?.length || 0
                });
            }
        } finally {
            this.stopProcessing();
            this.hideProgressSection();
        }
    }
    
    showProgressSection(textLength) {
        const progressSection = document.getElementById('progressSection');
        const estimatedChunks = Math.ceil(textLength / 4000);
        
        document.getElementById('totalChunks').textContent = estimatedChunks;
        document.getElementById('currentChunk').textContent = '0';
        document.getElementById('progressPercent').textContent = '0%';
        
        // Estimate time (rough calculation)
        const estimatedMinutes = Math.ceil(estimatedChunks * 5 / 60);
        document.getElementById('estimatedTime').textContent = 
            estimatedMinutes > 1 ? `~${estimatedMinutes} min` : '~1 min';
        
        progressSection.style.display = 'block';
        progressSection.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
    
    hideProgressSection() {
        const progressSection = document.getElementById('progressSection');
        progressSection.style.display = 'none';
    }
    
    updateProgress(current, total, status) {
        const progressFill = document.getElementById('progressFill');
        const progressPercent = document.getElementById('progressPercent');
        const progressText = document.getElementById('progressText');
        const currentChunk = document.getElementById('currentChunk');
        
        const percentage = Math.round((current / total) * 100);
        
        progressFill.style.width = `${percentage}%`;
        progressPercent.textContent = `${percentage}%`;
        progressText.textContent = status;
        currentChunk.textContent = current;
        
        // Add special handling for combination phase
        if (percentage === 100) {
            progressText.textContent = '🎵 Combining audio segments into final file...';
            progressPercent.textContent = 'Finalizing...';
        }
    }
    
    async processBatchSynthesis(formData) {
        const text = formData.get('text');
        const chunks = this.splitTextIntoChunks(text, 4000);
        const totalChunks = chunks.length;
        
        this.updateProgress(0, totalChunks, 'Initializing batch processing...');
        
        // Process chunks and combine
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
                    signal: this.currentController.signal
                });
                
                if (response.ok) {
                    const blob = await response.blob();
                    audioChunks.push(blob);
                } else {
                    console.warn(`Chunk ${i + 1} failed, skipping...`);
                }
                
                // Small delay to prevent overwhelming the server
                await new Promise(resolve => setTimeout(resolve, 500));
                
            } catch (error) {
                if (error.name === 'AbortError') {
                    throw error;
                }
                console.warn(`Error processing chunk ${i + 1}:`, error);
            }
        }
        
        if (audioChunks.length === 0) {
            throw new Error('No chunks could be processed successfully');
        }
        
        this.updateProgress(totalChunks, totalChunks, 'Combining audio chunks...');
        
        // Combine audio chunks (simple concatenation for now)
        const combinedBlob = new Blob(audioChunks, { type: audioChunks[0].type });
        
        // Update progress to show combination phase
        this.updateProgress(totalChunks, totalChunks, '🎵 Combining audio segments into final file...');
        
        // Wait a bit to show the combination message
        await new Promise(resolve => setTimeout(resolve, 1000));
        
        // Create a mock response object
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
                }
            }
        };
    }
    
    splitTextIntoChunks(text, maxLength = 4000) {
        const chunks = [];
        const sentences = text.split(/[.!?]+/).filter(s => s.trim().length > 0);
        
        let currentChunk = '';
        
        for (const sentence of sentences) {
            const trimmedSentence = sentence.trim() + '.';
            
            if (currentChunk.length + trimmedSentence.length <= maxLength) {
                currentChunk += (currentChunk ? ' ' : '') + trimmedSentence;
            } else {
                if (currentChunk) {
                    chunks.push(currentChunk);
                }
                
                if (trimmedSentence.length > maxLength) {
                    // Split very long sentences by words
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
        
        if (currentChunk) {
            chunks.push(currentChunk);
        }
        
        return chunks.filter(chunk => chunk.trim().length > 0);
    }
    
    // ── Reader Mode ─────────────────────────────────────────────────────────

    /**
     * Toggle Reader Mode.
     * When ON: shows language-colored preview of current textarea text.
     * On next synthesis, uses /synthesize_v2 and loads HighlightPlayer.
     */
    toggleReaderMode() {
        this.readerModeActive = !this.readerModeActive;
        const toggle = document.getElementById('readerModeToggle');
        const panel  = document.getElementById('readerPanel');

        toggle.classList.toggle('reader-active', this.readerModeActive);

        if (this.readerModeActive) {
            panel.style.display = 'block';
            const text = document.getElementById('text').value.trim();
            if (text) {
                const { html, wordCount, enTerms } = PremiumTTSApp.textToSmartSpans(text);
                document.getElementById('readerPreview').innerHTML   = html;
                document.getElementById('readerPlayerContainer').innerHTML = '';
                this._updateReaderStats(wordCount, enTerms, null);
            }
            panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
            this.showStatus('Режим чтения включён. Нажмите «Synthesize Speech» — слова будут подсвечены.', 'info');
        } else {
            panel.style.display = 'none';
            if (this.readerPlayer) {
                this.readerPlayer.destroy();
                this.readerPlayer = null;
            }
        }
    }

    /**
     * After /synthesize_v2 returns, replace the preview with HighlightPlayer.
     */
    setupReaderPlayer(data) {
        const container = document.getElementById('readerPlayerContainer');
        const preview   = document.getElementById('readerPreview');

        // Clear the static preview — player takes over
        preview.innerHTML = '';

        if (!this.readerPlayer) {
            this.readerPlayer = new HighlightPlayer(container, { wordLevel: true });
        }
        this.readerPlayer.load(data.file_url, data.segments || []);
        setTimeout(() => this.readerPlayer.play(), 120);

        const wordCount = (data.segments || []).reduce(
            (a, s) => a + s.text.trim().split(/\s+/).length, 0
        );
        const enTerms = (data.segments || [])
            .filter(s => s.language === 'en-US')
            .reduce((a, s) => a + s.text.trim().split(/\s+/).length, 0);
        this._updateReaderStats(wordCount, enTerms, data.processing_time_ms);

        document.getElementById('readerPanel').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    _updateReaderStats(wordCount, enTerms, processingMs) {
        const el = document.getElementById('readerStats');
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
     * Core function: converts plain text → HTML with <span> per word.
     *
     * EN words (majority Latin chars) get class "lang-en" and show in blue color
     * even BEFORE synthesis — as a visual "bilingual map" of the text.
     *
     * Returns { html, wordCount, enTerms }
     */
    static textToSmartSpans(text) {
        const isMostlyLatin = (word) => {
            const lat = (word.match(/[a-zA-Z]/g) || []).length;
            const cyr = (word.match(/[а-яёА-ЯЁ]/g) || []).length;
            return lat > 0 && lat >= cyr;
        };

        // Strip leading/trailing punctuation to detect language, keep original token
        const stripPunct = (s) => s
            .replace(/^[«"'([\-–—]+/g, '')
            .replace(/[»"'.!?,;:)\]–—]+$/g, '');

        const tokenizePara = (paragraph) => {
            const tokenPattern = /(\s+|[«"“][^»"”]+[»"”]|[\p{L}\p{N}]+(?:[-–—'][\p{L}\p{N}]+)*|[^\s\p{L}\p{N}])/gu;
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
                // Preserve whitespace as-is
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
                // XSS-safe
                const safe = token.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
                html += `<span class="rm-word ${langClass}" id="${id}" data-idx="${wordIdx}">${safe}</span>`;
                wordIdx++;
            }

            html += '</p>';
        }

        return { html, wordCount: wordIdx, enTerms };
    }

    // ────────────────────────────────────────────────────────────────────────

    startProcessing() {
        this.isProcessing = true;
        const btn = document.getElementById('synthesisBtn');
        btn.disabled = true;
        btn.classList.add('processing');
        btn.innerHTML = `
            <div class="loading-dots">
                <div class="loading-dot"></div>
                <div class="loading-dot"></div>
                <div class="loading-dot"></div>
            </div>
            Processing...
        `;
        
        this.showStatus('🎙️ Synthesizing speech, please wait...', 'info');
    }
    
    stopProcessing() {
        this.isProcessing = false;
        const btn = document.getElementById('synthesisBtn');
        btn.disabled = false;
        btn.classList.remove('processing');
        btn.innerHTML = `
            <i class="fas fa-play"></i>
            Synthesize Speech
        `;
        this.currentController = null;
    }
    
    setupAudioPlayer(audioUrl, filename, fileSize) {
        const audioSection = document.getElementById('audioSection');
        const audioPlayer = document.getElementById('audioPlayer');
        const fileNameSpan = document.getElementById('audioFileName');
        const fileSizeSpan = document.getElementById('audioFileSize');
        const downloadBtn = document.getElementById('audioDownloadBtn');

        audioPlayer.src = audioUrl;
        audioPlayer.load();
        fileNameSpan.textContent = filename;
        fileSizeSpan.textContent = `${(fileSize / 1024 / 1024).toFixed(1)} MB`;
        if (downloadBtn) {
            downloadBtn.href = audioUrl;
            downloadBtn.download = filename;
        }
        
        audioSection.style.display = 'block';
        audioSection.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        
        // Auto-play if possible
        audioPlayer.play().catch(e => console.log('Auto-play blocked:', e));
    }
    
    showStatus(message, type) {
        const statusEl = document.getElementById('statusMessage');
        statusEl.className = `status-message status-${type}`;
        statusEl.innerHTML = message;
        statusEl.style.display = 'block';
        
        // Auto-hide after 5 seconds for success messages
        if (type === 'success' || type === 'info') {
            setTimeout(() => {
                statusEl.style.display = 'none';
            }, 5000);
        }
    }
    
    async loadFileHistory() {
        try {
            const response = await fetch('/files');
            const files = await response.json();
            
            const filesList = document.getElementById('filesList');
            
            if (files.length === 0) {
                filesList.innerHTML = `
                    <div style="text-align: center; color: var(--text-secondary); padding: 2rem;">
                        <i class="fas fa-file-audio" style="font-size: 2rem; margin-bottom: 1rem; opacity: 0.5;"></i>
                        <p>No files generated yet</p>
                    </div>
                `;
                return;
            }
            
            filesList.innerHTML = files.map(file => `
                <div class="file-item">
                    <div class="file-info">
                        <div class="file-icon">
                            <i class="fas fa-file-audio"></i>
                        </div>
                        <div class="file-details">
                            <h4>${file.name}</h4>
                            <div class="file-meta">${file.size} • ${file.time}</div>
                        </div>
                    </div>
                    <div class="file-actions">
                        <button class="action-btn play-btn" onclick="app.playFile('${file.name}')">
                            <i class="fas fa-play"></i> Play
                        </button>
                        <a href="/audio/${file.name}" download class="action-btn download-btn">
                            <i class="fas fa-download"></i> Download
                        </a>
                    </div>
                </div>
            `).join('');
            
        } catch (error) {
            console.error('Error loading file history:', error);
        }
    }

    async loadMyHistory() {
        try {
            const response = await fetch('/api/history', { credentials: 'include' });
            const data = await response.json();
            const files = data.files || [];
            const el = document.getElementById('myHistoryList');
            if (files.length === 0) {
                el.innerHTML = `
                    <div style="text-align: center; color: var(--text-secondary); padding: 1.5rem;">
                        <i class="fas fa-folder-open" style="font-size: 1.5rem; opacity: 0.5;"></i>
                        <p style="margin-top: 0.5rem;">История по этой сессии пуста. Выполните синтез — запись появится здесь.</p>
                    </div>
                `;
                return;
            }
            const formatSize = (bytes) => bytes ? (bytes / 1024).toFixed(1) + ' KB' : '—';
            const formatDate = (ts) => {
                if (!ts) return '—';
                try {
                    const d = new Date(ts);
                    return isNaN(d.getTime()) ? ts : d.toLocaleString('ru-RU');
                } catch (_) { return ts; }
            };
            el.innerHTML = files.map(f => `
                <div class="file-item" style="margin-bottom: 0.75rem;">
                    <div class="file-info">
                        <div class="file-icon"><i class="fas fa-file-audio"></i></div>
                        <div class="file-details">
                            <h4 style="font-size: 0.95rem;">${(f.filename || '').replace(/</g, '&lt;')}</h4>
                            <div class="file-meta">${formatSize(f.file_size)} • ${f.voice || ''} • ${f.language || ''} • ${formatDate(f.created_at)}</div>
                            ${f.text_preview ? `<div style="font-size: 0.8rem; color: var(--text-secondary); margin-top: 0.25rem;">${(f.text_preview + '').substring(0, 60).replace(/</g, '&lt;')}…</div>` : ''}
                        </div>
                    </div>
                    <div class="file-actions">
                        <button class="action-btn play-btn" onclick="app.playFile('${(f.filename || '').replace(/'/g, "\\'")}')"><i class="fas fa-play"></i> Play</button>
                        <a href="/audio/${(f.filename || '').replace(/"/g, '&quot;')}" download class="action-btn download-btn"><i class="fas fa-download"></i> Download</a>
                    </div>
                </div>
            `).join('');
        } catch (error) {
            console.error('Error loading my history:', error);
            document.getElementById('myHistoryList').innerHTML = `
                <div style="text-align: center; color: var(--text-secondary); padding: 1rem;">Не удалось загрузить историю.</div>
            `;
        }
    }

    async loadUserStats() {
        try {
            const response = await fetch('/api/stats', { credentials: 'include' });
            const data = await response.json();
            const stats = data.stats || {};
            const el = document.getElementById('userStats');
            if (!stats.total_syntheses && !stats.successful && !stats.failed) {
                el.innerHTML = `
                    <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 1rem;">
                        <div style="background: var(--hover-bg); padding: 1rem; border-radius: 8px; text-align: center;">
                            <div style="font-size: 1.5rem; font-weight: 600;">0</div>
                            <div style="font-size: 0.8rem; color: var(--text-secondary);">Синтезов</div>
                        </div>
                        <div style="background: var(--hover-bg); padding: 1rem; border-radius: 8px; text-align: center;">
                            <div style="font-size: 1.5rem; font-weight: 600; color: var(--success);">0</div>
                            <div style="font-size: 0.8rem; color: var(--text-secondary);">Успешно</div>
                        </div>
                        <div style="background: var(--hover-bg); padding: 1rem; border-radius: 8px; text-align: center;">
                            <div style="font-size: 1.5rem; font-weight: 600; color: var(--danger);">0</div>
                            <div style="font-size: 0.8rem; color: var(--text-secondary);">Ошибок</div>
                        </div>
                        <div style="background: var(--hover-bg); padding: 1rem; border-radius: 8px; text-align: center;">
                            <div style="font-size: 1.5rem; font-weight: 600;">—</div>
                            <div style="font-size: 0.8rem; color: var(--text-secondary);">Ср. время (мс)</div>
                        </div>
                        <div style="background: var(--hover-bg); padding: 1rem; border-radius: 8px; text-align: center;">
                            <div style="font-size: 1.5rem; font-weight: 600;">0</div>
                            <div style="font-size: 0.8rem; color: var(--text-secondary);">Символов</div>
                        </div>
                    </div>
                `;
                return;
            }
            const total = stats.total_syntheses || 0;
            const ok = stats.successful || 0;
            const fail = stats.failed || 0;
            const avgMs = stats.avg_time_ms != null ? stats.avg_time_ms : 0;
            const chars = stats.total_characters || 0;
            el.innerHTML = `
                <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 1rem;">
                    <div style="background: var(--hover-bg); padding: 1rem; border-radius: 8px; text-align: center;">
                        <div style="font-size: 1.5rem; font-weight: 600;">${total}</div>
                        <div style="font-size: 0.8rem; color: var(--text-secondary);">Синтезов</div>
                    </div>
                    <div style="background: var(--hover-bg); padding: 1rem; border-radius: 8px; text-align: center;">
                        <div style="font-size: 1.5rem; font-weight: 600; color: var(--success);">${ok}</div>
                        <div style="font-size: 0.8rem; color: var(--text-secondary);">Успешно</div>
                    </div>
                    <div style="background: var(--hover-bg); padding: 1rem; border-radius: 8px; text-align: center;">
                        <div style="font-size: 1.5rem; font-weight: 600; color: var(--danger);">${fail}</div>
                        <div style="font-size: 0.8rem; color: var(--text-secondary);">Ошибок</div>
                    </div>
                    <div style="background: var(--hover-bg); padding: 1rem; border-radius: 8px; text-align: center;">
                        <div style="font-size: 1.5rem; font-weight: 600;">${avgMs}</div>
                        <div style="font-size: 0.8rem; color: var(--text-secondary);">Ср. время (мс)</div>
                    </div>
                    <div style="background: var(--hover-bg); padding: 1rem; border-radius: 8px; text-align: center;">
                        <div style="font-size: 1.5rem; font-weight: 600;">${chars}</div>
                        <div style="font-size: 0.8rem; color: var(--text-secondary);">Символов</div>
                    </div>
                </div>
            `;
        } catch (error) {
            console.error('Error loading user stats:', error);
            document.getElementById('userStats').innerHTML = `<div style="color: var(--text-secondary);">Не удалось загрузить статистику.</div>`;
        }
    }
    
    async cleanupFiles(days = 7) {
        if (!confirm(`Удалить все файлы старше ${days} дней?`)) {
            return;
        }
        
        try {
            const response = await fetch(`/files/cleanup?days=${days}`, {
                method: 'DELETE'
            });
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
    
    async deleteAllFiles() {
        if (!confirm('⚠️ ВНИМАНИЕ! Вы уверены, что хотите удалить ВСЕ аудио файлы? Это действие нельзя отменить!')) {
            return;
        }
        
        try {
            const response = await fetch('/files/all', {
                method: 'DELETE'
            });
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
    
    playFile(filename) {
        const audioPlayer = document.getElementById('audioPlayer');
        const audioSection = document.getElementById('audioSection');
        
        audioPlayer.src = `/audio/${filename}`;
        audioPlayer.load();
        audioSection.style.display = 'block';
        audioSection.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        
        document.getElementById('audioFileName').textContent = filename;
        audioPlayer.play().catch(e => console.log('Playback error:', e));
    }
    
    // Utility method for detecting mixed language content
    detectLanguageMix(text) {
        const cyrillicPattern = /[а-яё]/i;
        const latinPattern = /[a-z]/i;
        
        return cyrillicPattern.test(text) && latinPattern.test(text);
    }

    // Simple analytics tracking (privacy-friendly, no external services)
    trackEvent(eventName, data = {}) {
        const event = {
            name: eventName,
            timestamp: Date.now(),
            sessionDuration: Date.now() - this.analytics.sessionStart,
            ...data
        };
        
        this.analytics.events.push(event);
        
        // Log to console in dev mode
        if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
            console.log('📊 Analytics:', eventName, data);
        }
        
        // Optionally send to backend (commented out for privacy)
        // fetch('/api/analytics', { 
        //     method: 'POST', 
        //     headers: { 'Content-Type': 'application/json' },
        //     body: JSON.stringify(event)
        // });
    }

    // Get analytics summary
    getAnalyticsSummary() {
        return {
            sessionDuration: Math.floor((Date.now() - this.analytics.sessionStart) / 1000),
            totalEvents: this.analytics.events.length,
            synthCount: this.analytics.synthCount,
            errorCount: this.analytics.errorCount,
            events: this.analytics.events
        };
    }
}


// Initialize app when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.app = new PremiumTTSApp();
});

// Add some utility functions
window.addEventListener('beforeunload', (e) => {
    if (window.app && window.app.isProcessing) {
        e.preventDefault();
        e.returnValue = 'Speech synthesis in progress. Are you sure you want to leave?';
    }
});

// Keyboard shortcuts
document.addEventListener('keydown', (e) => {
    // Ctrl/Cmd + Enter to synthesize
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault();
        if (window.app && !window.app.isProcessing) {
            document.getElementById('synthesisBtn').click();
        }
    }
    
    // Escape to cancel
    if (e.key === 'Escape' && window.app && window.app.isProcessing && window.app.currentController) {
        window.app.currentController.abort();
    }
}); 