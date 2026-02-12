/**
 * PremiumTTS Book Reader - Interactive Reading with Synchronized Highlighting
 * 2026 Modern Implementation
 */

class BookReader {
    constructor() {
        this.sentences = [];
        this.audioSegments = [];
        this.timestamps = [];
        this.currentIndex = 0;
        this.isPlaying = false;
        this.audio = new Audio();
        this.bookData = null;
        
        this.initElements();
        this.attachEventListeners();
    }

    initElements() {
        // Upload controls
        this.fileInput = document.getElementById('bookFile');
        this.fileLabel = document.getElementById('fileLabel');
        this.prepareBtn = document.getElementById('prepareBtn');
        this.languageSelect = document.getElementById('language');
        this.voiceSelect = document.getElementById('voice');
        this.speedSelect = document.getElementById('speed');
        
        // Stats
        this.statsContainer = document.getElementById('stats');
        this.sentenceCount = document.getElementById('sentenceCount');
        this.durationDisplay = document.getElementById('duration');
        this.progressDisplay = document.getElementById('progress');
        
        // Reader
        this.loading = document.getElementById('loading');
        this.readerSection = document.getElementById('readerSection');
        this.bookText = document.getElementById('bookText');
        
        // Player
        this.playBtn = document.getElementById('playBtn');
        this.prevBtn = document.getElementById('prevBtn');
        this.nextBtn = document.getElementById('nextBtn');
        this.progressBar = document.getElementById('progressBar');
        this.progressFill = document.getElementById('progressFill');
        this.currentSentenceDisplay = document.getElementById('currentSentence');
        this.currentTimeDisplay = document.getElementById('currentTime');
    }

    attachEventListeners() {
        // File selection
        this.fileInput.addEventListener('change', (e) => this.handleFileSelect(e));
        
        // Prepare button
        this.prepareBtn.addEventListener('click', () => this.prepareBook());
        
        // Player controls
        this.playBtn.addEventListener('click', () => this.togglePlay());
        this.prevBtn.addEventListener('click', () => this.previous());
        this.nextBtn.addEventListener('click', () => this.next());
        
        // Progress bar seek
        this.progressBar.addEventListener('click', (e) => this.seek(e));
        
        // Audio events
        this.audio.addEventListener('ended', () => this.onAudioEnded());
        this.audio.addEventListener('timeupdate', () => this.updateProgress());
        this.audio.addEventListener('error', (e) => this.handleAudioError(e));
        
        // Keyboard shortcuts
        document.addEventListener('keydown', (e) => this.handleKeyPress(e));
    }

    handleFileSelect(event) {
        const file = event.target.files[0];
        if (!file) return;
        
        if (!file.name.endsWith('.txt')) {
            alert('Пожалуйста, выберите текстовый файл (.txt)');
            return;
        }
        
        this.fileLabel.textContent = `📄 ${file.name}`;
        this.prepareBtn.disabled = false;
        this.selectedFile = file;
    }

    async prepareBook() {
        if (!this.selectedFile) return;
        
        try {
            // Show loading
            this.loading.style.display = 'block';
            this.readerSection.classList.remove('active');
            this.prepareBtn.disabled = true;
            
            // Read file
            const text = await this.readFile(this.selectedFile);
            
            // Prepare request
            const formData = new FormData();
            formData.append('text', text);
            formData.append('language', this.languageSelect.value);
            formData.append('voice', this.voiceSelect.value);
            formData.append('speed', this.speedSelect.value);
            
            // Send to API with progress tracking
            const response = await fetch('/book/prepare', {
                method: 'POST',
                body: formData
            });
            
            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Ошибка подготовки книги');
            }
            
            // Stream response for progress updates
            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = '';
            
            while (true) {
                const {done, value} = await reader.read();
                if (done) break;
                
                buffer += decoder.decode(value, {stream: true});
            }
            
            this.bookData = JSON.parse(buffer);
            
            // Initialize reader
            this.initializeReader();
            
            // Show stats
            this.showStats();
            
            // Hide loading, show reader
            this.loading.style.display = 'none';
            this.readerSection.classList.add('active');
            
        } catch (error) {
            console.error('Prepare error:', error);
            alert(`Ошибка: ${error.message}`);
            this.loading.style.display = 'none';
            this.prepareBtn.disabled = false;
        }
    }

    readFile(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = (e) => resolve(e.target.result);
            reader.onerror = reject;
            reader.readAsText(file);
        });
    }

    initializeReader() {
        const data = this.bookData;
        
        this.sentences = data.sentences;
        this.audioSegments = data.audio_segments.map(path => `/audio_files/${path.split('/').pop()}`);
        this.timestamps = data.timestamps;
        this.currentIndex = 0;
        
        // Render text with sentences
        this.renderText();
        
        // Update displays
        this.updateCurrentSentence();
        this.updateTimeDisplay();
    }

    renderText() {
        this.bookText.innerHTML = '';
        
        this.sentences.forEach((sentence, index) => {
            const span = document.createElement('span');
            span.className = 'sentence';
            span.textContent = sentence;
            span.dataset.index = index;
            
            // Click to jump to sentence
            span.addEventListener('click', () => {
                this.jumpToSentence(index);
            });
            
            this.bookText.appendChild(span);
            
            // Add space after sentence
            if (index < this.sentences.length - 1) {
                this.bookText.appendChild(document.createTextNode(' '));
            }
        });
    }

    showStats() {
        const data = this.bookData.metadata;
        
        this.sentenceCount.textContent = data.sentence_count;
        this.durationDisplay.textContent = this.formatDuration(data.estimated_duration);
        this.progressDisplay.textContent = '100%';
        
        this.statsContainer.style.display = 'flex';
    }

    togglePlay() {
        if (this.isPlaying) {
            this.pause();
        } else {
            this.play();
        }
    }

    async play() {
        if (this.currentIndex >= this.sentences.length) {
            this.currentIndex = 0;
        }
        
        this.isPlaying = true;
        this.playBtn.textContent = '⏸';
        this.highlightSentence(this.currentIndex);
        
        try {
            this.audio.src = this.audioSegments[this.currentIndex];
            this.audio.playbackRate = parseFloat(this.speedSelect.value);
            await this.audio.play();
        } catch (error) {
            console.error('Play error:', error);
            this.pause();
        }
    }

    pause() {
        this.isPlaying = false;
        this.playBtn.textContent = '▶';
        this.audio.pause();
    }

    stop() {
        this.pause();
        this.audio.currentTime = 0;
        this.clearHighlight();
    }

    previous() {
        if (this.currentIndex > 0) {
            this.currentIndex--;
            if (this.isPlaying) {
                this.play();
            } else {
                this.highlightSentence(this.currentIndex);
                this.updateCurrentSentence();
            }
        }
    }

    next() {
        if (this.currentIndex < this.sentences.length - 1) {
            this.currentIndex++;
            if (this.isPlaying) {
                this.play();
            } else {
                this.highlightSentence(this.currentIndex);
                this.updateCurrentSentence();
            }
        } else {
            this.stop();
        }
    }

    onAudioEnded() {
        if (this.currentIndex < this.sentences.length - 1) {
            this.currentIndex++;
            this.play();
        } else {
            // Book finished
            this.stop();
            this.currentIndex = 0;
            this.updateCurrentSentence();
        }
    }

    jumpToSentence(index) {
        this.currentIndex = index;
        this.clearHighlight();
        
        if (this.isPlaying) {
            this.play();
        } else {
            this.highlightSentence(index);
            this.updateCurrentSentence();
        }
    }

    highlightSentence(index) {
        this.clearHighlight();
        
        const sentences = this.bookText.querySelectorAll('.sentence');
        if (sentences[index]) {
            sentences[index].classList.add('active');
            
            // Scroll into view
            sentences[index].scrollIntoView({
                behavior: 'smooth',
                block: 'center'
            });
        }
        
        this.updateCurrentSentence();
    }

    clearHighlight() {
        const active = this.bookText.querySelector('.sentence.active');
        if (active) {
            active.classList.remove('active');
        }
    }

    updateCurrentSentence() {
        const current = this.currentIndex + 1;
        const total = this.sentences.length;
        this.currentSentenceDisplay.textContent = `${current} / ${total}`;
    }

    updateProgress() {
        if (!this.isPlaying) return;
        
        const currentSentenceTime = this.audio.currentTime;
        const totalSentenceTime = this.audio.duration || 1;
        
        // Progress within current sentence
        const sentenceProgress = (currentSentenceTime / totalSentenceTime) * 100;
        
        // Overall progress
        const overallProgress = ((this.currentIndex + (sentenceProgress / 100)) / this.sentences.length) * 100;
        this.progressFill.style.width = `${overallProgress}%`;
        
        // Update time display
        this.updateTimeDisplay();
    }

    updateTimeDisplay() {
        const currentTime = this.timestamps[this.currentIndex] + (this.audio.currentTime || 0);
        const totalTime = this.bookData.metadata.estimated_duration;
        
        this.currentTimeDisplay.textContent = 
            `${this.formatDuration(currentTime)} / ${this.formatDuration(totalTime)}`;
    }

    seek(event) {
        const rect = this.progressBar.getBoundingClientRect();
        const clickX = event.clientX - rect.left;
        const percentage = clickX / rect.width;
        
        // Calculate which sentence this corresponds to
        const targetIndex = Math.floor(percentage * this.sentences.length);
        this.jumpToSentence(Math.max(0, Math.min(targetIndex, this.sentences.length - 1)));
    }

    handleAudioError(event) {
        console.error('Audio error:', event);
        alert('Ошибка воспроизведения аудио');
        this.pause();
    }

    handleKeyPress(event) {
        // Only handle if reader is active
        if (!this.readerSection.classList.contains('active')) return;
        
        switch (event.code) {
            case 'Space':
                event.preventDefault();
                this.togglePlay();
                break;
            case 'ArrowLeft':
                event.preventDefault();
                this.previous();
                break;
            case 'ArrowRight':
                event.preventDefault();
                this.next();
                break;
        }
    }

    formatDuration(seconds) {
        const mins = Math.floor(seconds / 60);
        const secs = Math.floor(seconds % 60);
        return `${mins}:${secs.toString().padStart(2, '0')}`;
    }
}

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.bookReader = new BookReader();
    console.log('📖 BookReader initialized');
});
