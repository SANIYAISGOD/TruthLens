// TruthLens Popup Script
class TruthLensPopup {
  constructor() {
    this.API_URL = 'http://localhost:5000';
    this.currentTranscription = '';
    this.isRecording = false;
    this.recordingStartTime = null;
    this.recordingTimer = null;
    this.mediaRecorder = null;
    this.tabAudioStream = null;
    this.audioChunks = [];
    this.captionCaptureActive = false;
    
    this.init();
  }

  async init() {
    await this.loadSettings();
    this.setupEventListeners();
    this.checkYouTubeStatus();
    this.loadHistory();
    this.checkForSelectedText();
    this.checkForPendingResult();
  }

  async checkForPendingResult() {
    // Check if there's a pending analysis result from YouTube button
    const data = await chrome.storage.local.get(['pendingAnalysis', 'pendingResult']);
    if (data.pendingResult) {
      // Clear the pending data
      chrome.storage.local.remove(['pendingAnalysis', 'pendingResult']);
      
      // Show the result
      this.showResults(data.pendingResult);
      this.showNotification('YouTube video analyzed!', 'success');
    }
  }

  async loadSettings() {
    const settings = await chrome.storage.local.get(['apiUrl', 'geminiKey', 'autoAnalyze', 'showNotifications']);
    if (settings.apiUrl) {
      this.API_URL = settings.apiUrl;
      document.getElementById('api-url').value = settings.apiUrl;
    }
    if (settings.geminiKey) {
      document.getElementById('gemini-key').value = settings.geminiKey;
    }
    document.getElementById('auto-analyze').checked = settings.autoAnalyze || false;
    document.getElementById('show-notifications').checked = settings.showNotifications !== false;
  }

  setupEventListeners() {
    // Tab Navigation
    document.querySelectorAll('.tab-btn').forEach(btn => {
      btn.addEventListener('click', (e) => this.switchTab(e.target.dataset.tab));
    });

    // Text Analysis
    const textInput = document.getElementById('text-input');
    textInput.addEventListener('input', () => {
      document.getElementById('char-count').textContent = textInput.value.length;
    });
    
    document.getElementById('analyze-text-btn').addEventListener('click', () => {
      this.analyzeText(textInput.value);
    });

    // Audio Capture
    document.getElementById('start-capture').addEventListener('click', () => this.startAudioCapture());
    document.getElementById('stop-capture').addEventListener('click', () => this.stopAudioCapture());
    document.getElementById('analyze-audio-btn').addEventListener('click', () => {
      this.analyzeText(this.currentTranscription);
    });

    // Results
    document.getElementById('close-results').addEventListener('click', () => {
      document.getElementById('results-section').classList.add('hidden');
    });

    // History
    document.getElementById('clear-history').addEventListener('click', () => this.clearHistory());

    // Settings
    document.getElementById('settings-btn').addEventListener('click', () => {
      document.getElementById('settings-modal').classList.remove('hidden');
    });
    document.getElementById('close-settings').addEventListener('click', () => {
      document.getElementById('settings-modal').classList.add('hidden');
    });
    document.getElementById('save-settings').addEventListener('click', () => this.saveSettings());
  }

  switchTab(tabName) {
    // Update tab buttons
    document.querySelectorAll('.tab-btn').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.tab === tabName);
    });
    
    // Update tab content
    document.querySelectorAll('.tab-content').forEach(content => {
      content.classList.toggle('active', content.id === `${tabName}-tab`);
    });
  }

  async checkYouTubeStatus() {
    try {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      const isYouTube = tab.url && tab.url.includes('youtube.com/watch');
      
      const statusElement = document.getElementById('youtube-status');
      const statusText = document.getElementById('youtube-status-text');
      
      if (isYouTube) {
        statusElement.classList.add('active');
        statusText.textContent = 'YouTube video detected!';
        document.getElementById('start-capture').disabled = false;
      } else {
        statusElement.classList.remove('active');
        statusText.textContent = 'Not on YouTube video page';
        document.getElementById('start-capture').disabled = true;
      }
    } catch (error) {
      console.error('Error checking YouTube status:', error);
    }
  }

  async checkForSelectedText() {
    try {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      
      const result = await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        function: () => window.getSelection().toString()
      });
      
      if (result[0]?.result) {
        const selectedText = result[0].result.trim();
        if (selectedText.length > 10) {
          document.getElementById('text-input').value = selectedText;
          document.getElementById('char-count').textContent = selectedText.length;
        }
      }
    } catch (error) {
      console.error('Error getting selected text:', error);
    }
  }

  async startAudioCapture() {
    try {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });

      this.captionCaptureActive = false;

      // Start caption capture as fallback for environments where tab audio capture is blocked.
      try {
        const captionStartResponse = await chrome.tabs.sendMessage(tab.id, { action: 'startCapture' });
        this.captionCaptureActive = !!(captionStartResponse && captionStartResponse.success);
      } catch (captionError) {
        console.warn('Caption capture unavailable:', captionError);
      }

      // Request tab stream ID from service worker and capture real tab audio.
      try {
        const streamResponse = await chrome.runtime.sendMessage({
          action: 'captureTabAudio',
          tabId: tab.id
        });

        if (!streamResponse || !streamResponse.success || !streamResponse.streamId) {
          throw new Error(streamResponse?.error || 'Failed to initialize tab audio capture');
        }

        this.tabAudioStream = await navigator.mediaDevices.getUserMedia({
          audio: {
            mandatory: {
              chromeMediaSource: 'tab',
              chromeMediaSourceId: streamResponse.streamId
            }
          },
          video: false
        });

        const preferredMimeTypes = [
          'audio/webm;codecs=opus',
          'audio/webm',
          'audio/ogg;codecs=opus',
          'audio/mp4'
        ];

        let recorderOptions = {};
        const supportedType = preferredMimeTypes.find(type => MediaRecorder.isTypeSupported(type));
        if (supportedType) {
          recorderOptions = { mimeType: supportedType };
        }

        this.audioChunks = [];
        this.mediaRecorder = new MediaRecorder(this.tabAudioStream, recorderOptions);
        this.mediaRecorder.ondataavailable = (event) => {
          if (event.data && event.data.size > 0) {
            this.audioChunks.push(event.data);
          }
        };
        this.mediaRecorder.start(1000);
      } catch (audioError) {
        console.error('Tab audio capture unavailable:', audioError);

        if (this.tabAudioStream) {
          this.tabAudioStream.getTracks().forEach(track => track.stop());
        }
        this.tabAudioStream = null;
        this.mediaRecorder = null;
        this.audioChunks = [];

        if (!this.captionCaptureActive) {
          throw audioError;
        }

        this.showNotification('Tab audio capture blocked, using captions/transcript fallback.', 'warning');
      }
      
      this.isRecording = true;
      this.recordingStartTime = Date.now();
      
      // Update UI
      document.getElementById('start-capture').disabled = true;
      document.getElementById('stop-capture').disabled = false;
      document.getElementById('recording-indicator').classList.add('active');
      
      // Start timer
      this.recordingTimer = setInterval(() => {
        const elapsed = Math.floor((Date.now() - this.recordingStartTime) / 1000);
        const minutes = Math.floor(elapsed / 60).toString().padStart(2, '0');
        const seconds = (elapsed % 60).toString().padStart(2, '0');
        document.getElementById('recording-time').textContent = `${minutes}:${seconds}`;
      }, 1000);
      
    } catch (error) {
      console.error('Error starting audio capture:', error);
      this.cleanupAudioCapture();
      this.showNotification('Failed to start audio capture', 'error');
    }
  }

  async stopAudioCapture() {
    try {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });

      // Stop tab audio recorder and capture fallback transcript in parallel.
      const audioBufferPromise = this.stopMediaRecorderAndGetBuffer();

      let response = null;
      if (this.captionCaptureActive) {
        try {
          response = await chrome.tabs.sendMessage(tab.id, { action: 'stopCapture' });
        } catch (captionError) {
          console.warn('Caption stop failed:', captionError);
        }
      }

      const audioBuffer = await audioBufferPromise;
      
      this.isRecording = false;
      clearInterval(this.recordingTimer);
      
      // Update UI
      document.getElementById('start-capture').disabled = false;
      document.getElementById('stop-capture').disabled = true;
      document.getElementById('recording-indicator').classList.remove('active');
      
      // Prefer real tab audio. Use captions/transcript as fallback.
      if (audioBuffer && audioBuffer.byteLength > 0) {
        await this.transcribeAudio(audioBuffer);
      } else if (response && response.transcript) {
        await this.transcribeAudio(response.transcript);
      } else if (response && response.audioBlob) {
        await this.transcribeAudio(response.audioBlob);
      } else if (response && response.success === false) {
        this.showNotification(response.error || 'No transcript available', 'error');
      } else {
        this.showNotification('No audio or transcript captured', 'warning');
      }

      this.cleanupAudioCapture();
      
    } catch (error) {
      console.error('Error stopping audio capture:', error);
      this.cleanupAudioCapture();
      this.showNotification('Failed to stop audio capture', 'error');
    }
  }

  async stopMediaRecorderAndGetBuffer() {
    if (!this.mediaRecorder) {
      return null;
    }

    const recorder = this.mediaRecorder;

    if (recorder.state === 'inactive') {
      if (!this.audioChunks.length) {
        return null;
      }
      const existingBlob = new Blob(this.audioChunks, { type: recorder.mimeType || 'audio/webm' });
      return existingBlob.arrayBuffer();
    }

    return new Promise((resolve) => {
      recorder.onstop = async () => {
        try {
          if (!this.audioChunks.length) {
            resolve(null);
            return;
          }

          const audioBlob = new Blob(this.audioChunks, { type: recorder.mimeType || 'audio/webm' });
          const buffer = await audioBlob.arrayBuffer();
          resolve(buffer);
        } catch (error) {
          console.error('Failed to build audio buffer:', error);
          resolve(null);
        }
      };

      try {
        recorder.stop();
      } catch (error) {
        console.error('Recorder stop error:', error);
        resolve(null);
      }
    });
  }

  cleanupAudioCapture() {
    this.captionCaptureActive = false;

    if (this.tabAudioStream) {
      this.tabAudioStream.getTracks().forEach(track => track.stop());
      this.tabAudioStream = null;
    }

    this.mediaRecorder = null;
    this.audioChunks = [];
  }

  async handleTranscriptResponse(response) {
    // Handle transcript from YouTube capture
    if (response && response.success && response.transcript) {
      this.currentTranscription = response.transcript;
      document.getElementById('transcription-text').textContent = 
        response.transcript.substring(0, 500) + (response.transcript.length > 500 ? '...' : '');
      document.getElementById('analyze-audio-btn').disabled = false;
      this.showNotification(`Got transcript (${response.method || 'auto'})`, 'success');
    } else if (response && response.error) {
      this.showNotification(response.error, 'error');
    }
  }

  async transcribeAudio(audioData) {
    this.showLoading('Transcribing audio...', 'extract');
    
    try {
      // Check if this is a transcript (string) or audio data (array)
      if (typeof audioData === 'string') {
        // It's already transcribed text from YouTube
        this.currentTranscription = audioData;
        document.getElementById('transcription-text').textContent = 
          audioData.substring(0, 500) + (audioData.length > 500 ? '...' : '');
        document.getElementById('analyze-audio-btn').disabled = false;
        this.hideLoading();
        return;
      }

      // It's audio data, send to backend for transcription
      const formData = new FormData();
      formData.append('audio', new Blob([audioData], { type: 'audio/webm' }), 'recording.webm');
      
      const response = await fetch(`${this.API_URL}/api/transcribe`, {
        method: 'POST',
        body: formData
      });
      
      if (!response.ok) throw new Error('Transcription failed');
      
      const data = await response.json();
      this.currentTranscription = data.transcription || data.transcript;
      
      document.getElementById('transcription-text').textContent = this.currentTranscription;
      document.getElementById('analyze-audio-btn').disabled = false;
      
      this.hideLoading();
      
    } catch (error) {
      console.error('Transcription error:', error);
      this.hideLoading();
      this.showNotification('Failed to transcribe audio', 'error');
    }
  }

  async analyzeText(text) {
    if (!text || text.trim().length < 10) {
      this.showNotification('Please enter at least 10 characters to analyze', 'warning');
      return;
    }

    console.log('[TruthLens] Starting analysis for text:', text.substring(0, 100) + '...');
    this.showLoading('Starting analysis...', 'extract');

    try {
      // Step 1: Extract keywords
      console.log('[TruthLens] Step 1: Extracting keywords...');
      this.updateLoadingStep('extract');
      const keywordsResponse = await fetch(`${this.API_URL}/api/extract-keywords`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: text.trim() })
      });
      
      console.log('[TruthLens] Keywords response status:', keywordsResponse.status);
      if (!keywordsResponse.ok) {
        const errorText = await keywordsResponse.text();
        console.error('[TruthLens] Keywords error:', errorText);
        throw new Error('Keyword extraction failed: ' + errorText);
      }
      const keywordsData = await keywordsResponse.json();
      console.log('[TruthLens] Extracted keywords:', keywordsData.keywords);

      // Step 2: Search sources
      console.log('[TruthLens] Step 2: Searching sources...');
      this.updateLoadingStep('search');
      const sourcesResponse = await fetch(`${this.API_URL}/api/search-sources`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ keywords: keywordsData.keywords })
      });
      
      console.log('[TruthLens] Sources response status:', sourcesResponse.status);
      if (!sourcesResponse.ok) {
        const errorText = await sourcesResponse.text();
        console.error('[TruthLens] Sources error:', errorText);
        throw new Error('Source search failed: ' + errorText);
      }
      const sourcesData = await sourcesResponse.json();
      console.log('[TruthLens] Found sources:', sourcesData.total, 'articles');

      // Step 3: Analyze content
      console.log('[TruthLens] Step 3: Analyzing content...');
      this.updateLoadingStep('analyze');
      const analysisResponse = await fetch(`${this.API_URL}/api/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          originalText: text.trim(),
          keywords: keywordsData.keywords,
          sources: sourcesData.articles
        })
      });
      
      console.log('[TruthLens] Analysis response status:', analysisResponse.status);
      if (!analysisResponse.ok) {
        const errorText = await analysisResponse.text();
        console.error('[TruthLens] Analysis error:', errorText);
        throw new Error('Analysis failed: ' + errorText);
      }
      const analysisData = await analysisResponse.json();
      console.log('[TruthLens] Analysis result:', analysisData.verdict, 'confidence:', analysisData.confidence);

      // Step 4: Check bias
      console.log('[TruthLens] Step 4: Checking bias...');
      this.updateLoadingStep('bias');
      const biasResponse = await fetch(`${this.API_URL}/api/check-bias`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: text.trim() })
      });
      
      console.log('[TruthLens] Bias response status:', biasResponse.status);
      if (!biasResponse.ok) {
        const errorText = await biasResponse.text();
        console.error('[TruthLens] Bias error:', errorText);
        throw new Error('Bias check failed: ' + errorText);
      }
      const biasData = await biasResponse.json();
      console.log('[TruthLens] Bias result:', biasData.bias);

      // Combine results and display
      const results = {
        ...analysisData,
        bias: biasData.bias,
        keywords: keywordsData.keywords,
        sources: sourcesData.articles
      };

      console.log('[TruthLens] Final results:', results);
      this.hideLoading();
      this.displayResults(results);
      this.saveToHistory(text, results);

    } catch (error) {
      console.error('[TruthLens] Analysis error:', error);
      this.hideLoading();
      this.showNotification(`Analysis failed: ${error.message}`, 'error');
    }
  }

  displayResults(results) {
    const resultsSection = document.getElementById('results-section');
    resultsSection.classList.remove('hidden');

    // Verdict
    const verdictBadge = document.getElementById('verdict-badge');
    const verdictIcon = document.getElementById('verdict-icon');
    const verdictText = document.getElementById('verdict-text');
    
    verdictBadge.className = 'verdict-badge';
    
    // Get confidence first so we can use it in the default case
    const confidence = results.confidence || 0;
    
    switch (results.verdict.toLowerCase()) {
      case 'true':
      case 'verified':
        verdictBadge.classList.add('true');
        verdictIcon.textContent = '✓';
        verdictText.textContent = 'Verified True';
        break;
      case 'likely_true':
      case 'likely true':
        verdictBadge.classList.add('true');
        verdictIcon.textContent = '✓';
        verdictText.textContent = 'Likely True';
        break;
      case 'false':
      case 'fake':
      case 'likely_false':
      case 'likely false':
        verdictBadge.classList.add('false');
        verdictIcon.textContent = '✗';
        verdictText.textContent = 'Likely False';
        break;
      case 'mixed':
      case 'partially true':
        verdictBadge.classList.add('mixed');
        verdictIcon.textContent = '⚠';
        verdictText.textContent = 'Mixed/Partially True';
        break;
      case 'suspicious':
        verdictBadge.classList.add('false');
        verdictIcon.textContent = '⚠';
        verdictText.textContent = 'Suspicious';
        break;
      case 'unverified':
      default:
        verdictBadge.classList.add('unverified');
        verdictText.textContent = 'Unverified';
        break;
    }

    // Confidence - update UI
    document.getElementById('confidence-fill').style.width = `${confidence}%`;
    document.getElementById('confidence-value').textContent = `${confidence}%`;

    // Bias
    const biasIndicator = document.getElementById('bias-indicator');
    const biasDescription = document.getElementById('bias-description');
    
    let biasPosition = 50; // Default center
    let biasText = 'Neutral';
    
    if (results.bias) {
      switch (results.bias.leaning?.toLowerCase()) {
        case 'far-left':
          biasPosition = 5;
          biasText = 'Far-Left';
          break;
        case 'left':
        case 'left-leaning':
          biasPosition = 15;
          biasText = 'Left-Leaning';
          break;
        case 'center-left':
          biasPosition = 30;
          biasText = 'Center-Left';
          break;
        case 'center':
        case 'neutral':
          biasPosition = 50;
          biasText = 'Neutral/Center';
          break;
        case 'center-right':
          biasPosition = 70;
          biasText = 'Center-Right';
          break;
        case 'right':
        case 'right-leaning':
          biasPosition = 85;
          biasText = 'Right-Leaning';
          break;
        case 'far-right':
          biasPosition = 95;
          biasText = 'Far-Right';
          break;
        default:
          // Use position value from API if leaning label doesn't match
          if (results.bias.position !== undefined) {
            biasPosition = Math.round((results.bias.position + 100) / 2);
            biasText = results.bias.leaning || 'Unknown';
          }
      }
    }
    
    biasIndicator.style.left = `${biasPosition}%`;
    biasDescription.textContent = `${biasText}${results.bias?.explanation ? ': ' + results.bias.explanation : ''}`;

    // Findings
    const findingsList = document.getElementById('findings-list');
    findingsList.innerHTML = '';
    
    if (results.findings && results.findings.length > 0) {
      results.findings.forEach(finding => {
        const li = document.createElement('li');
        li.textContent = finding;
        findingsList.appendChild(li);
      });
    } else {
      const li = document.createElement('li');
      li.textContent = 'No specific findings available';
      findingsList.appendChild(li);
    }

    // Sources
    const sourcesList = document.getElementById('sources-list');
    sourcesList.innerHTML = '';
    
    if (results.sources && results.sources.length > 0) {
      results.sources.slice(0, 5).forEach(source => {
        const a = document.createElement('a');
        a.href = source.url;
        a.target = '_blank';
        a.className = 'source-item';
        a.innerHTML = `
          <span class="source-icon">📰</span>
          <span class="source-title">${source.title || source.url}</span>
        `;
        sourcesList.appendChild(a);
      });
    } else {
      sourcesList.innerHTML = '<p style="font-size: 12px; color: var(--text-secondary);">No sources found</p>';
    }

    // Full Analysis Link
    const fullAnalysisLink = document.getElementById('full-analysis-link');
    if (results.analysisId) {
      fullAnalysisLink.href = `${this.API_URL}/analysis/${results.analysisId}`;
    } else {
      fullAnalysisLink.href = `${this.API_URL}/analysis?data=${encodeURIComponent(JSON.stringify(results))}`;
    }
  }

  showLoading(message, step) {
    const overlay = document.getElementById('loading-overlay');
    overlay.classList.remove('hidden');
    document.getElementById('loading-text').textContent = message;
    this.updateLoadingStep(step);
  }

  hideLoading() {
    document.getElementById('loading-overlay').classList.add('hidden');
    document.querySelectorAll('.loading-steps .step').forEach(step => {
      step.classList.remove('active', 'completed');
    });
  }

  updateLoadingStep(stepName) {
    const steps = document.querySelectorAll('.loading-steps .step');
    let foundCurrent = false;
    
    steps.forEach(step => {
      const stepId = step.dataset.step;
      if (stepId === stepName) {
        step.classList.add('active');
        step.classList.remove('completed');
        foundCurrent = true;
      } else if (!foundCurrent) {
        step.classList.remove('active');
        step.classList.add('completed');
      } else {
        step.classList.remove('active', 'completed');
      }
    });
  }

  async loadHistory() {
    const { analysisHistory } = await chrome.storage.local.get('analysisHistory');
    const historyList = document.getElementById('history-list');
    
    if (!analysisHistory || analysisHistory.length === 0) {
      historyList.innerHTML = '<p class="empty-history">No analysis history yet...</p>';
      return;
    }

    historyList.innerHTML = '';
    analysisHistory.slice(0, 10).forEach((item, index) => {
      const div = document.createElement('div');
      div.className = 'history-item';
      
      let verdictClass = 'verdict-mixed';
      if (item.verdict?.toLowerCase() === 'true' || item.verdict?.toLowerCase() === 'verified') {
        verdictClass = 'verdict-true';
      } else if (item.verdict?.toLowerCase() === 'false' || item.verdict?.toLowerCase() === 'fake') {
        verdictClass = 'verdict-false';
      }

      div.innerHTML = `
        <div class="title">${item.text.substring(0, 50)}...</div>
        <div class="meta">
          <span>${new Date(item.timestamp).toLocaleDateString()}</span>
          <span class="verdict ${verdictClass}">${item.verdict || 'Unknown'}</span>
        </div>
      `;
      
      div.addEventListener('click', () => {
        document.getElementById('text-input').value = item.text;
        document.getElementById('char-count').textContent = item.text.length;
        this.switchTab('text');
        if (item.results) {
          this.displayResults(item.results);
        }
      });
      
      historyList.appendChild(div);
    });
  }

  async saveToHistory(text, results) {
    const { analysisHistory = [] } = await chrome.storage.local.get('analysisHistory');
    
    analysisHistory.unshift({
      text: text.substring(0, 500),
      verdict: results.verdict,
      results: results,
      timestamp: new Date().toISOString()
    });

    // Keep only last 50 items
    if (analysisHistory.length > 50) {
      analysisHistory.pop();
    }

    await chrome.storage.local.set({ analysisHistory });
    this.loadHistory();
  }

  async clearHistory() {
    await chrome.storage.local.remove('analysisHistory');
    this.loadHistory();
    this.showNotification('History cleared', 'success');
  }

  async saveSettings() {
    const settings = {
      apiUrl: document.getElementById('api-url').value || 'http://localhost:5000',
      geminiKey: document.getElementById('gemini-key').value,
      autoAnalyze: document.getElementById('auto-analyze').checked,
      showNotifications: document.getElementById('show-notifications').checked
    };

    await chrome.storage.local.set(settings);
    this.API_URL = settings.apiUrl;
    
    document.getElementById('settings-modal').classList.add('hidden');
    this.showNotification('Settings saved!', 'success');
  }

  showNotification(message, type = 'info') {
    // Create a simple notification
    const notification = document.createElement('div');
    notification.style.cssText = `
      position: fixed;
      top: 10px;
      left: 50%;
      transform: translateX(-50%);
      padding: 10px 20px;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 500;
      z-index: 2000;
      animation: slideDown 0.3s ease;
    `;

    switch (type) {
      case 'success':
        notification.style.background = 'rgba(40, 167, 69, 0.9)';
        notification.style.color = 'white';
        break;
      case 'error':
        notification.style.background = 'rgba(220, 53, 69, 0.9)';
        notification.style.color = 'white';
        break;
      case 'warning':
        notification.style.background = 'rgba(255, 193, 7, 0.9)';
        notification.style.color = 'black';
        break;
      default:
        notification.style.background = 'rgba(74, 144, 217, 0.9)';
        notification.style.color = 'white';
    }

    notification.textContent = message;
    document.body.appendChild(notification);

    setTimeout(() => {
      notification.remove();
    }, 3000);
  }
}

// Initialize popup
document.addEventListener('DOMContentLoaded', () => {
  new TruthLensPopup();
});
