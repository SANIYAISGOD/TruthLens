// TruthLens Content Script

(function() {
  'use strict';

  let quickCheckOverlay = null;
  let notificationElement = null;

  // Initialize content script
  function init() {
    setupMessageListener();
    setupSelectionListener();
    injectStyles();
  }

  // Listen for messages from background script
  function setupMessageListener() {
    chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
      switch (request.action) {
        case 'showNotification':
          showNotification(request.message, request.type);
          break;

        case 'showQuickCheckLoading':
          showQuickCheckLoading();
          break;

        case 'showQuickCheckResult':
          showQuickCheckResult(request.result);
          break;

        case 'youtubeDetected':
          console.log('TruthLens: YouTube video detected');
          break;

        case 'getSelectedText':
          sendResponse({ text: window.getSelection().toString() });
          break;
      }
    });
  }

  // Listen for text selection
  function setupSelectionListener() {
    let selectionTimeout = null;

    document.addEventListener('mouseup', (e) => {
      // Clear previous timeout
      if (selectionTimeout) {
        clearTimeout(selectionTimeout);
      }

      // Delay to allow selection to complete
      selectionTimeout = setTimeout(() => {
        const selectedText = window.getSelection().toString().trim();
        
        if (selectedText.length >= 50) {
          showSelectionTooltip(e, selectedText);
        } else {
          hideSelectionTooltip();
        }
      }, 300);
    });

    // Hide tooltip when clicking elsewhere
    document.addEventListener('mousedown', (e) => {
      if (!e.target.closest('.truthlens-tooltip')) {
        hideSelectionTooltip();
      }
    });
  }

  // Inject custom styles
  function injectStyles() {
    const style = document.createElement('style');
    style.textContent = `
      .truthlens-tooltip {
        position: absolute;
        z-index: 999999;
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
        border: 1px solid #4A90D9;
        border-radius: 8px;
        padding: 8px 12px;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
        display: flex;
        gap: 8px;
        animation: truthlens-fadeIn 0.2s ease;
      }

      @keyframes truthlens-fadeIn {
        from { opacity: 0; transform: translateY(5px); }
        to { opacity: 1; transform: translateY(0); }
      }

      .truthlens-tooltip-btn {
        padding: 6px 12px;
        border: none;
        border-radius: 6px;
        font-size: 12px;
        font-weight: 500;
        cursor: pointer;
        display: flex;
        align-items: center;
        gap: 6px;
        transition: all 0.2s ease;
        color: white;
      }

      .truthlens-tooltip-btn.primary {
        background: linear-gradient(135deg, #4A90D9, #3A7BC8);
      }

      .truthlens-tooltip-btn.secondary {
        background: rgba(255, 255, 255, 0.1);
      }

      .truthlens-tooltip-btn:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 8px rgba(74, 144, 217, 0.4);
      }

      .truthlens-overlay {
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 999999;
        width: 320px;
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
        border: 1px solid #2a2a4a;
        border-radius: 12px;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
        overflow: hidden;
        animation: truthlens-slideIn 0.3s ease;
      }

      @keyframes truthlens-slideIn {
        from { opacity: 0; transform: translateX(20px); }
        to { opacity: 1; transform: translateX(0); }
      }

      .truthlens-overlay-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 12px 16px;
        background: rgba(0, 0, 0, 0.2);
        border-bottom: 1px solid #2a2a4a;
      }

      .truthlens-overlay-title {
        display: flex;
        align-items: center;
        gap: 8px;
        color: white;
        font-size: 14px;
        font-weight: 600;
      }

      .truthlens-close-btn {
        width: 24px;
        height: 24px;
        border: none;
        border-radius: 50%;
        background: rgba(255, 255, 255, 0.1);
        color: #b8b8d1;
        font-size: 16px;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        transition: all 0.2s ease;
      }

      .truthlens-close-btn:hover {
        background: #dc3545;
        color: white;
      }

      .truthlens-overlay-content {
        padding: 16px;
        color: white;
      }

      .truthlens-loading {
        text-align: center;
        padding: 20px;
      }

      .truthlens-spinner {
        width: 40px;
        height: 40px;
        border: 3px solid #2a2a4a;
        border-top-color: #4A90D9;
        border-radius: 50%;
        animation: truthlens-spin 1s linear infinite;
        margin: 0 auto 12px;
      }

      @keyframes truthlens-spin {
        to { transform: rotate(360deg); }
      }

      .truthlens-loading-text {
        color: #b8b8d1;
        font-size: 13px;
      }

      .truthlens-result {
        text-align: center;
      }

      .truthlens-verdict {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        padding: 10px 20px;
        border-radius: 20px;
        font-size: 16px;
        font-weight: 600;
        margin-bottom: 12px;
      }

      .truthlens-verdict.true {
        background: rgba(40, 167, 69, 0.2);
        color: #28a745;
        border: 1px solid #28a745;
      }

      .truthlens-verdict.false {
        background: rgba(220, 53, 69, 0.2);
        color: #dc3545;
        border: 1px solid #dc3545;
      }

      .truthlens-verdict.mixed {
        background: rgba(255, 193, 7, 0.2);
        color: #ffc107;
        border: 1px solid #ffc107;
      }

      .truthlens-verdict.unverified {
        background: rgba(108, 117, 125, 0.2);
        color: #6c757d;
        border: 1px solid #6c757d;
      }

      .truthlens-confidence {
        font-size: 12px;
        color: #b8b8d1;
        margin-bottom: 12px;
      }

      .truthlens-summary {
        font-size: 13px;
        color: #e0e0e0;
        line-height: 1.5;
        text-align: left;
        margin-bottom: 12px;
      }

      .truthlens-full-btn {
        display: block;
        width: 100%;
        padding: 10px;
        background: linear-gradient(135deg, #667eea, #764ba2);
        color: white;
        border: none;
        border-radius: 8px;
        font-size: 13px;
        font-weight: 500;
        cursor: pointer;
        text-align: center;
        text-decoration: none;
        transition: all 0.2s ease;
      }

      .truthlens-full-btn:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
      }

      .truthlens-notification {
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 9999999;
        padding: 12px 20px;
        border-radius: 8px;
        font-size: 13px;
        font-weight: 500;
        color: white;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
        animation: truthlens-fadeIn 0.3s ease;
      }

      .truthlens-notification.success {
        background: rgba(40, 167, 69, 0.95);
      }

      .truthlens-notification.error {
        background: rgba(220, 53, 69, 0.95);
      }

      .truthlens-notification.warning {
        background: rgba(255, 193, 7, 0.95);
        color: black;
      }

      .truthlens-notification.info {
        background: rgba(74, 144, 217, 0.95);
      }
    `;
    document.head.appendChild(style);
  }

  // Show selection tooltip
  let selectionTooltip = null;

  function showSelectionTooltip(event, text) {
    hideSelectionTooltip();

    const selection = window.getSelection();
    const range = selection.getRangeAt(0);
    const rect = range.getBoundingClientRect();

    selectionTooltip = document.createElement('div');
    selectionTooltip.className = 'truthlens-tooltip';
    selectionTooltip.innerHTML = `
      <button class="truthlens-tooltip-btn primary" data-action="analyze">
        🔍 Fact Check
      </button>
      <button class="truthlens-tooltip-btn secondary" data-action="quick">
        ⚡ Quick Check
      </button>
    `;

    // Position tooltip
    selectionTooltip.style.top = `${rect.bottom + window.scrollY + 10}px`;
    selectionTooltip.style.left = `${rect.left + window.scrollX}px`;

    // Add event listeners
    selectionTooltip.querySelector('[data-action="analyze"]').addEventListener('click', () => {
      chrome.runtime.sendMessage({
        action: 'analyzeFromContent',
        text: text
      });
      hideSelectionTooltip();
    });

    selectionTooltip.querySelector('[data-action="quick"]').addEventListener('click', () => {
      performQuickCheck(text);
      hideSelectionTooltip();
    });

    document.body.appendChild(selectionTooltip);
  }

  function hideSelectionTooltip() {
    if (selectionTooltip) {
      selectionTooltip.remove();
      selectionTooltip = null;
    }
  }

  // Show quick check loading overlay
  function showQuickCheckLoading() {
    removeQuickCheckOverlay();

    quickCheckOverlay = document.createElement('div');
    quickCheckOverlay.className = 'truthlens-overlay';
    quickCheckOverlay.innerHTML = `
      <div class="truthlens-overlay-header">
        <div class="truthlens-overlay-title">
          <span>🔍</span> TruthLens
        </div>
        <button class="truthlens-close-btn">×</button>
      </div>
      <div class="truthlens-overlay-content">
        <div class="truthlens-loading">
          <div class="truthlens-spinner"></div>
          <p class="truthlens-loading-text">Analyzing content...</p>
        </div>
      </div>
    `;

    quickCheckOverlay.querySelector('.truthlens-close-btn').addEventListener('click', removeQuickCheckOverlay);
    document.body.appendChild(quickCheckOverlay);
  }

  // Show quick check result
  function showQuickCheckResult(result) {
    if (!quickCheckOverlay) {
      showQuickCheckLoading();
    }

    const content = quickCheckOverlay.querySelector('.truthlens-overlay-content');
    
    let verdictClass = 'unverified';
    let verdictIcon = '?';
    let verdictText = 'Unverified';

    if (result.verdict) {
      switch (result.verdict.toLowerCase()) {
        case 'true':
        case 'verified':
          verdictClass = 'true';
          verdictIcon = '✓';
          verdictText = 'Verified True';
          break;
        case 'false':
        case 'fake':
          verdictClass = 'false';
          verdictIcon = '✗';
          verdictText = 'Likely False';
          break;
        case 'mixed':
        case 'partially true':
          verdictClass = 'mixed';
          verdictIcon = '⚠';
          verdictText = 'Mixed';
          break;
      }
    }

    content.innerHTML = `
      <div class="truthlens-result">
        <div class="truthlens-verdict ${verdictClass}">
          <span>${verdictIcon}</span>
          <span>${verdictText}</span>
        </div>
        <div class="truthlens-confidence">
          Confidence: ${result.confidence || 0}%
        </div>
        <p class="truthlens-summary">${result.summary || 'No summary available.'}</p>
        <a href="${result.analysisUrl || '#'}" target="_blank" class="truthlens-full-btn">
          View Full Analysis
        </a>
      </div>
    `;
  }

  // Remove quick check overlay
  function removeQuickCheckOverlay() {
    if (quickCheckOverlay) {
      quickCheckOverlay.remove();
      quickCheckOverlay = null;
    }
  }

  // Show notification
  function showNotification(message, type = 'info') {
    // Remove existing notification
    if (notificationElement) {
      notificationElement.remove();
    }

    notificationElement = document.createElement('div');
    notificationElement.className = `truthlens-notification ${type}`;
    notificationElement.textContent = message;

    document.body.appendChild(notificationElement);

    // Auto-remove after 3 seconds
    setTimeout(() => {
      if (notificationElement) {
        notificationElement.remove();
        notificationElement = null;
      }
    }, 3000);
  }

  // Perform quick check from content script
  async function performQuickCheck(text) {
    showQuickCheckLoading();

    try {
      const response = await chrome.runtime.sendMessage({
        action: 'analyzeText',
        text: text
      });

      if (response.success) {
        showQuickCheckResult(response.result);
      } else {
        showNotification('Analysis failed. Please try again.', 'error');
        removeQuickCheckOverlay();
      }
    } catch (error) {
      console.error('Quick check error:', error);
      showNotification('Analysis failed. Please try again.', 'error');
      removeQuickCheckOverlay();
    }
  }

  // Initialize when DOM is ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
