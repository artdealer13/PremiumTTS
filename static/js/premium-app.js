class PremiumTTSApp {
    constructor() {
        this.appName = 'MAgNOlia TTS';
        this.currentLanguage = 'ru-RU';
        this.selectedVoice = null;
        this.selectedVoiceRu = null;
        this.mixedLanguageMode = false;
        this.isProcessing = false;
        this.currentController = null;
        
        this.voices = {
            'ru-RU': [
                // Standard voices
                {
                    id: 'alena',
                    name: 'Алена',
                    category: 'Standard',
                    gender: 'female',
                    description: 'Приятный женский голос',
                    emoji: '👩',
                    premium: false
                },
                {
                    id: 'filipp',
                    name: 'Филипп',
                    category: 'Standard',
                    gender: 'male',
                    description: 'Мужской голос среднего тембра',
                    emoji: '👨',
                    premium: false
                },
                {
                    id: 'ermil',
                    name: 'Ермил',
                    category: 'Standard',
                    gender: 'male',
                    description: 'Выразительный мужской голос',
                    emoji: '👨',
                    premium: false
                },
                {
                    id: 'jane',
                    name: 'Джейн',
                    category: 'Standard',
                    gender: 'female',
                    description: 'Энергичный женский голос',
                    emoji: '👩',
                    premium: false
                },
                {
                    id: 'omazh',
                    name: 'Омаж',
                    category: 'Standard',
                    gender: 'male',
                    description: 'Глубокий мужской голос',
                    emoji: '👨',
                    premium: false
                },
                {
                    id: 'zahar',
                    name: 'Захар',
                    category: 'Standard',
                    gender: 'male',
                    description: 'Спокойный мужской голос',
                    emoji: '👨',
                    premium: false
                },
                {
                    id: 'dasha',
                    name: 'Даша',
                    category: 'Standard',
                    gender: 'female',
                    description: 'Молодой женский голос',
                    emoji: '👩',
                    premium: false
                },
                {
                    id: 'julia',
                    name: 'Юлия',
                    category: 'Standard',
                    gender: 'female',
                    description: 'Профессиональный женский голос',
                    emoji: '👩',
                    premium: false
                },
                {
                    id: 'lera',
                    name: 'Лера',
                    category: 'Standard',
                    gender: 'female',
                    description: 'Дружелюбный женский голос',
                    emoji: '👩',
                    premium: false
                },
                {
                    id: 'masha',
                    name: 'Маша',
                    category: 'Standard',
                    gender: 'female',
                    description: 'Теплый женский голос',
                    emoji: '👩',
                    premium: false
                },
                {
                    id: 'marina',
                    name: 'Марина',
                    category: 'Standard',
                    gender: 'female',
                    description: 'Элегантный женский голос',
                    emoji: '👩',
                    premium: false
                },
                {
                    id: 'alexander',
                    name: 'Александр',
                    category: 'Standard',
                    gender: 'male',
                    description: 'Авторитетный мужской голос',
                    emoji: '👨',
                    premium: false
                },
                {
                    id: 'kirill',
                    name: 'Кирилл',
                    category: 'Standard',
                    gender: 'male',
                    description: 'Современный мужской голос',
                    emoji: '👨',
                    premium: false
                },
                {
                    id: 'anton',
                    name: 'Антон',
                    category: 'Standard',
                    gender: 'male',
                    description: 'Динамичный мужской голос',
                    emoji: '👨',
                    premium: false
                },
                // Premium voices
                {
                    id: 'oksana',
                    name: 'Оксана',
                    category: 'Premium',
                    gender: 'female',
                    description: 'Премиальный женский голос',
                    emoji: '⭐',
                    premium: true
                },
                // Children voices
                {
                    id: 'amira',
                    name: 'Амира',
                    category: 'Children',
                    gender: 'female',
                    description: 'Детский женский голос',
                    emoji: '👧',
                    premium: false
                },
                {
                    id: 'madi',
                    name: 'Мади',
                    category: 'Children',
                    gender: 'male',
                    description: 'Детский мужской голос',
                    emoji: '👦',
                    premium: false
                }
            ],
            'en-US': [
                {
                    id: 'john',
                    name: 'John',
                    category: 'Standard',
                    gender: 'male',
                    description: 'Classic American male voice',
                    emoji: '👨',
                    premium: false
                },
                {
                    id: 'lea',
                    name: 'Lea',
                    category: 'Standard',
                    gender: 'female',
                    description: 'Professional female voice',
                    emoji: '👩',
                    premium: false
                },
                {
                    id: 'brian',
                    name: 'Brian',
                    category: 'Standard',
                    gender: 'male',
                    description: 'Friendly American male voice',
                    emoji: '👨',
                    premium: false
                },
                {
                    id: 'linda',
                    name: 'Linda',
                    category: 'Standard',
                    gender: 'female',
                    description: 'Warm female voice',
                    emoji: '👩',
                    premium: false
                },
                {
                    id: 'amira',
                    name: 'Amira',
                    category: 'Premium',
                    gender: 'female',
                    description: 'Premium American female voice',
                    emoji: '⭐',
                    premium: true
                },
                {
                    id: 'madirus',
                    name: 'Madirus',
                    category: 'Premium',
                    gender: 'male',
                    description: 'Premium expressive male voice',
                    emoji: '⭐',
                    premium: true
                },
                {
                    id: 'nick',
                    name: 'Nick',
                    category: 'Premium',
                    gender: 'male',
                    description: 'Premium dynamic male voice',
                    emoji: '⭐',
                    premium: true
                },
                {
                    id: 'madi',
                    name: 'Madi',
                    category: 'Premium',
                    gender: 'female',
                    description: 'Premium conversational female voice',
                    emoji: '⭐',
                    premium: true
                },
                {
                    id: 'alyss',
                    name: 'Alyss',
                    category: 'Premium',
                    gender: 'female',
                    description: 'Premium sophisticated female voice',
                    emoji: '⭐',
                    premium: true
                },
                {
                    id: 'davis',
                    name: 'Davis',
                    category: 'Premium',
                    gender: 'male',
                    description: 'Premium authoritative male voice',
                    emoji: '⭐',
                    premium: true
                },
                {
                    id: 'jordan',
                    name: 'Jordan',
                    category: 'Premium',
                    gender: 'unisex',
                    description: 'Premium versatile voice',
                    emoji: '⭐',
                    premium: true
                },
                {
                    id: 'jordan',
                    name: 'Jordan',
                    category: 'Premium',
                    gender: 'unisex',
                    description: 'Premium versatile voice',
                    emoji: '⭐',
                    premium: true
                },
                {
                    id: 'marina',
                    name: 'Marina',
                    category: 'Premium',
                    gender: 'female',
                    description: 'Premium elegant female voice',
                    emoji: '⭐',
                    premium: true
                }
            ]
        };
        
        this.init();
    }
    
    init() {
        this.setupEventListeners();
        this.updateVoiceGrid();
        this.loadFileHistory();
        this.setupCharCounter();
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
        
        // Text area character counter
        document.getElementById('text').addEventListener('input', () => this.updateCharCounter());
        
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
            this.updateMixedVoiceGrid();
            this.showStatus('🎯 Mixed language mode: один голос читает все с правильным акцентом!', 'success');
        } else {
            singleSection.style.display = 'block';
            dualSection.style.display = 'none';
            this.updateVoiceGrid();
            this.showStatus('Single language mode enabled', 'info');
        }
    }
    
    updateVoiceGrid() {
        const grid = document.getElementById('voiceGrid');
        // Show only premium voices
        const allVoices = this.voices[this.currentLanguage];
        const premiumVoices = allVoices.filter(v => v.premium);
        
        if (premiumVoices.length === 0) {
            grid.innerHTML = '<div style="text-align: center; padding: 2rem; color: var(--text-secondary);">No premium voices available</div>';
            return;
        }
        
        grid.innerHTML = premiumVoices.map(voice => `
            <div class="voice-card" data-voice="${voice.id}" onclick="app.selectVoice('${voice.id}')">
                <div class="voice-avatar" style="background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);">
                    ⭐
                </div>
                <div class="voice-name">${voice.name}</div>
                <div class="voice-desc">${voice.description}</div>
                <div style="color: var(--accent-purple); font-size: 0.75rem; margin-top: 0.25rem; font-weight: 600;">PREMIUM</div>
            </div>
        `).join('');
        
        // Select first premium voice by default
        if (!this.selectedVoice || !premiumVoices.find(v => v.id === this.selectedVoice)) {
            this.selectVoice(premiumVoices[0].id);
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
        
        // Update UI - check both old dual grid and new mixed grid
        document.querySelectorAll('#voiceGridRu .voice-card, #voiceGridMixed .voice-card').forEach(card => {
            card.classList.toggle('selected', card.dataset.voice === voiceId);
        });
    }
    
    selectVoiceEn(voiceId) {
        // Deprecated - now using single voice for mixed mode
        // This method is kept for backward compatibility but does nothing
        this.selectVoiceRu(voiceId);
    }
    
    updateMixedVoiceGrid() {
        // KILLER FEATURE: Show premium voices that work best for mixed language
        // Prefer Russian premium voices as they adapt better to English
        const gridMixed = document.getElementById('voiceGridMixed');
        const allVoicesRu = this.voices['ru-RU'];
        const premiumVoicesRu = allVoicesRu.filter(v => v.premium);
        
        if (premiumVoicesRu.length === 0) {
            gridMixed.innerHTML = '<div style="text-align: center; padding: 2rem; color: var(--text-secondary);">No premium voices available</div>';
            return;
        }
        
        gridMixed.innerHTML = premiumVoicesRu.map(voice => `
            <div class="voice-card" data-voice="${voice.id}" onclick="app.selectVoiceRu('${voice.id}')">
                <div class="voice-avatar" style="background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);">
                    ⭐
                </div>
                <div class="voice-name">${voice.name}</div>
                <div class="voice-desc">${voice.description}</div>
                <div style="color: var(--accent-purple); font-size: 0.75rem; margin-top: 0.25rem; font-weight: 600;">PREMIUM</div>
                <div style="color: var(--accent-blue); font-size: 0.7rem; margin-top: 0.5rem; font-style: italic;">
                    🌐 Читает русский и английский с правильным акцентом
                </div>
            </div>
        `).join('');
        
        // Select default premium voice
        if (!this.selectedVoiceRu || !premiumVoicesRu.find(v => v.id === this.selectedVoiceRu)) {
            const premiumRu = premiumVoicesRu.find(v => v.id === 'oksana') || premiumVoicesRu[0];
            this.selectVoiceRu(premiumRu ? premiumRu.id : premiumVoicesRu[0].id);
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
        if (this.mixedLanguageMode && !this.selectedVoiceRu) {
            this.showStatus('Пожалуйста, выберите голос для смешанного режима', 'error');
            return;
        }
        
        // Check if it's a large text (>10k chars) and show progress
        const isLargeText = text.length > 10000;
        
        if (isLargeText) {
            this.showProgressSection(text.length);
        }
        
        this.startProcessing();
        
        try {
            const formData = new FormData();
            formData.append('text', text);
            // KILLER FEATURE: For mixed language, use ONE voice for all segments
            if (this.mixedLanguageMode) {
                if (!this.selectedVoiceRu) {
                    this.showStatus('Пожалуйста, выберите голос для смешанного режима', 'error');
                    return;
                }
                formData.append('voice', this.selectedVoiceRu);
                formData.append('voiceRu', this.selectedVoiceRu); // One voice for all
                formData.append('voiceEn', this.selectedVoiceRu); // Same voice, different language param
            } else {
                if (!this.selectedVoice) {
                    this.showStatus('Please select a voice', 'error');
                    return;
                }
                formData.append('voice', this.selectedVoice);
            }
            formData.append('format', document.getElementById('format').value);
            formData.append('sampleRate', document.getElementById('sampleRate').value);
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
                const errorData = await response.json().catch(() => ({}));
                throw new Error(errorData.detail || `HTTP ${response.status}: ${response.statusText}`);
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
            
            // Refresh file history
            setTimeout(() => this.loadFileHistory(), 1000);
            
        } catch (error) {
            if (error.name === 'AbortError') {
                this.showStatus('Synthesis cancelled', 'warning');
            } else {
                this.showStatus(`❌ ${error.message}`, 'error');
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
        
        audioPlayer.src = audioUrl;
        audioPlayer.load();
        fileNameSpan.textContent = filename;
        fileSizeSpan.textContent = `${(fileSize / 1024 / 1024).toFixed(1)} MB`;
        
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