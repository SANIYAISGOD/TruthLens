// TruthLens Background Service Worker
'use strict';

const API_URL = 'http://localhost:5000';

// Wrap everything in a try-catch for safety
try {
  // Create context menu on install
  chrome.runtime.onInstalled.addListener(() => {
    // Create context menu for text selection
    chrome.contextMenus.create({
      id: 'truthlens-analyze',
      title: '🔍 Analyze with TruthLens',
      contexts: ['selection']
    });

    chrome.contextMenus.create({
      id: 'truthlens-quick-check',
      title: '⚡ Quick Fact Check',
      contexts: ['selection']
    });

    // Set default settings
    chrome.storage.local.get(['apiUrl'], (result) => {
      if (!result.apiUrl) {
        chrome.storage.local.set({ apiUrl: API_URL });
      }
    });

    console.log('TruthLens extension installed');
  });

// Handle context menu clicks
chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  const selectedText = info.selectionText;

  if (!selectedText || selectedText.trim().length < 10) {
    // Notify user about minimum text requirement
    chrome.tabs.sendMessage(tab.id, {
      action: 'showNotification',
      message: 'Please select at least 10 characters to analyze',
      type: 'warning'
    });
    return;
  }

  if (info.menuItemId === 'truthlens-analyze') {
    // Open popup with selected text
    chrome.action.openPopup();
    
    // Store selected text for popup to use
    chrome.storage.local.set({ pendingAnalysis: selectedText });
  } else if (info.menuItemId === 'truthlens-quick-check') {
    // Perform quick check and show inline result
    await performQuickCheck(selectedText, tab);
  }
});

// Perform quick fact check
async function performQuickCheck(text, tab) {
  try {
    // Notify content script to show loading
    chrome.tabs.sendMessage(tab.id, {
      action: 'showQuickCheckLoading'
    });

    // Get API URL from settings
    const { apiUrl } = await chrome.storage.local.get(['apiUrl']);
    const baseUrl = apiUrl || API_URL;

    // Extract keywords
    const keywordsResponse = await fetch(`${baseUrl}/api/extract-keywords`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text })
    });

    if (!keywordsResponse.ok) throw new Error('Failed to extract keywords');
    const { keywords } = await keywordsResponse.json();

    // Quick analysis
    const analysisResponse = await fetch(`${baseUrl}/api/quick-check`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, keywords })
    });

    if (!analysisResponse.ok) throw new Error('Quick check failed');
    const result = await analysisResponse.json();

    // Send result to content script
    chrome.tabs.sendMessage(tab.id, {
      action: 'showQuickCheckResult',
      result: result
    });

  } catch (error) {
    console.error('Quick check error:', error);
    chrome.tabs.sendMessage(tab.id, {
      action: 'showNotification',
      message: 'Quick check failed. Please try again.',
      type: 'error'
    });
  }
}

// Handle messages from content scripts and popup
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  switch (request.action) {
    case 'getApiUrl':
      chrome.storage.local.get(['apiUrl'], (result) => {
        sendResponse({ apiUrl: result.apiUrl || API_URL });
      });
      return true;

    case 'analyzeText':
      handleAnalyzeText(request.text).then(result => {
        // Store the result for popup to access
        if (result.success) {
          chrome.storage.local.set({ 
            pendingAnalysis: request.text,
            pendingResult: result.result 
          });
        }
        sendResponse(result);
        // Open popup action (this will trigger the popup to show)
        chrome.action.openPopup().catch(() => {
          // If popup can't be opened, just store the result
          console.log('Could not open popup, result stored');
        });
      });
      return true;

    case 'transcribeAudio':
      handleTranscribeAudio(request.audioData).then(sendResponse);
      return true;

    case 'captureTabAudio':
      handleTabAudioCapture(request.tabId || sender?.tab?.id).then(sendResponse);
      return true;

    case 'openAnalysisPage':
      chrome.tabs.create({
        url: `${API_URL}/analysis/${request.analysisId}`
      });
      break;

    case 'getSelectedText':
      chrome.storage.local.get(['pendingAnalysis'], (result) => {
        if (result.pendingAnalysis) {
          sendResponse({ text: result.pendingAnalysis });
          chrome.storage.local.remove('pendingAnalysis');
        } else {
          sendResponse({ text: null });
        }
      });
      return true;
  }
});

// Handle text analysis request
async function handleAnalyzeText(text) {
  try {
    const { apiUrl } = await chrome.storage.local.get(['apiUrl']);
    const baseUrl = apiUrl || API_URL;

    // Step 1: Extract keywords
    const keywordsRes = await fetch(`${baseUrl}/api/extract-keywords`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text })
    });
    const { keywords } = await keywordsRes.json();

    // Step 2: Search sources
    const sourcesRes = await fetch(`${baseUrl}/api/search-sources`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ keywords })
    });
    const { articles } = await sourcesRes.json();

    // Step 3: Full analysis
    const analysisRes = await fetch(`${baseUrl}/api/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ originalText: text, keywords, sources: articles })
    });
    const analysis = await analysisRes.json();

    // Step 4: Bias check
    const biasRes = await fetch(`${baseUrl}/api/check-bias`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text })
    });
    const { bias } = await biasRes.json();

    return {
      success: true,
      result: { ...analysis, bias, keywords, sources: articles }
    };

  } catch (error) {
    console.error('Analysis error:', error);
    return { success: false, error: error.message };
  }
}

// Handle audio transcription
async function handleTranscribeAudio(audioData) {
  try {
    const { apiUrl } = await chrome.storage.local.get(['apiUrl']);
    const baseUrl = apiUrl || API_URL;

    const formData = new FormData();
    formData.append('audio', new Blob([audioData], { type: 'audio/webm' }));

    const response = await fetch(`${baseUrl}/api/transcribe`, {
      method: 'POST',
      body: formData
    });

    const result = await response.json();
    return { success: true, transcription: result.transcription };

  } catch (error) {
    console.error('Transcription error:', error);
    return { success: false, error: error.message };
  }
}

// Handle tab audio capture
async function handleTabAudioCapture(tabId) {
  try {
    if (!tabId) {
      throw new Error('No target tab ID provided for capture');
    }

    // Request tab capture permission
    const streamId = await chrome.tabCapture.getMediaStreamId({
      targetTabId: tabId
    });

    return { success: true, streamId };

  } catch (error) {
    console.error('Tab capture error:', error);
    return { success: false, error: error.message };
  }
}

// Listen for tab updates to detect YouTube
chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status === 'complete' && tab.url) {
    const isYouTube = tab.url.includes('youtube.com/watch');
    
    // Notify content script about YouTube status
    if (isYouTube) {
      chrome.tabs.sendMessage(tabId, {
        action: 'youtubeDetected',
        videoUrl: tab.url
      }).catch(() => {
        // Tab might not have content script yet
      });
    }
  }
});

// Handle keyboard shortcuts (only if commands API is available)
if (chrome.commands && chrome.commands.onCommand) {
  chrome.commands.onCommand.addListener(async (command) => {
    if (command === 'analyze-selection') {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      
      const result = await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        function: () => window.getSelection().toString()
      });

      if (result[0]?.result) {
        await performQuickCheck(result[0].result, tab);
      }
    }
  });
}

} catch (error) {
  console.error('TruthLens: Background script error:', error);
}
