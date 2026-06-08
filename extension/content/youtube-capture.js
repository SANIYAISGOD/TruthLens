// TruthLens YouTube Capture Script
// Uses YouTube's captions/transcript for reliable text extraction

(function() {
  'use strict';

  let isCapturing = false;
  let captureStartTime = 0;
  let capturedCaptions = [];
  let captionObserver = null;

  // Listen for messages from popup
  chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
    switch (request.action) {
      case 'startCapture':
        startCapture().then(sendResponse);
        return true;

      case 'stopCapture':
        stopCapture().then(sendResponse);
        return true;

      case 'getCaptureStatus':
        sendResponse({ isCapturing });
        break;

      case 'getYouTubeTranscript':
        getTranscript().then(sendResponse);
        return true;

      case 'youtubeDetected':
        addYouTubeIndicator();
        break;
    }
  });

  // Get the full transcript from YouTube
  async function getTranscript() {
    try {
      // Method 1: Try to get from YouTube's timedtext API
      const videoId = getVideoId();
      if (!videoId) {
        return { success: false, error: 'No video ID found' };
      }

      console.log('TruthLens: Getting transcript for video', videoId);

      // Try to fetch captions from YouTube
      const transcript = await fetchYouTubeTranscript(videoId);
      
      if (transcript) {
        return { success: true, transcript };
      }

      // Fallback: Try to extract from on-screen captions
      const onScreenText = extractOnScreenCaptions();
      if (onScreenText) {
        return { success: true, transcript: onScreenText };
      }

      return { success: false, error: 'No transcript available' };

    } catch (error) {
      console.error('TruthLens: Transcript error', error);
      return { success: false, error: error.message };
    }
  }

  // Get video ID from URL
  function getVideoId() {
    const urlParams = new URLSearchParams(window.location.search);
    return urlParams.get('v');
  }

  // Fetch transcript from YouTube's internal API
  async function fetchYouTubeTranscript(videoId) {
    try {
      // Get the page content to find caption tracks
      const response = await fetch(window.location.href);
      const html = await response.text();

      // Extract caption track URL from page
      const captionRegex = /"captionTracks":\s*(\[.*?\])/;
      const match = html.match(captionRegex);
      
      if (!match) {
        console.log('TruthLens: No caption tracks found in page');
        return null;
      }

      const captionTracks = JSON.parse(match[1]);
      
      // Prefer English captions
      let captionUrl = null;
      for (const track of captionTracks) {
        if (track.languageCode === 'en' || track.languageCode === 'en-US') {
          captionUrl = track.baseUrl;
          break;
        }
      }
      
      // Fallback to first available
      if (!captionUrl && captionTracks.length > 0) {
        captionUrl = captionTracks[0].baseUrl;
      }

      if (!captionUrl) {
        console.log('TruthLens: No caption URL found');
        return null;
      }

      // Fetch the captions
      const captionResponse = await fetch(captionUrl);
      const captionXml = await captionResponse.text();

      // Parse the XML
      const parser = new DOMParser();
      const doc = parser.parseFromString(captionXml, 'text/xml');
      const textNodes = doc.querySelectorAll('text');

      let transcript = '';
      textNodes.forEach(node => {
        transcript += node.textContent.replace(/&#39;/g, "'").replace(/&quot;/g, '"') + ' ';
      });

      console.log('TruthLens: Extracted transcript length:', transcript.length);
      return transcript.trim();

    } catch (error) {
      console.error('TruthLens: Error fetching transcript:', error);
      return null;
    }
  }

  // Extract captions that appear on screen
  function extractOnScreenCaptions() {
    // YouTube caption elements
    const captionContainer = document.querySelector('.ytp-caption-window-container');
    if (!captionContainer) return null;

    const segments = captionContainer.querySelectorAll('.ytp-caption-segment');
    if (segments.length === 0) return null;

    return Array.from(segments).map(s => s.textContent).join(' ');
  }

  // Start capturing live captions as video plays
  async function startCapture() {
    try {
      isCapturing = true;
      captureStartTime = Date.now();
      capturedCaptions = [];

      // Set up observer to watch for caption changes
      const captionContainer = document.querySelector('.ytp-caption-window-container') ||
                               document.querySelector('.captions-text');
      
      if (captionContainer) {
        captionObserver = new MutationObserver((mutations) => {
          mutations.forEach(mutation => {
            if (mutation.addedNodes.length > 0) {
              mutation.addedNodes.forEach(node => {
                if (node.textContent) {
                  capturedCaptions.push({
                    time: Date.now() - captureStartTime,
                    text: node.textContent.trim()
                  });
                }
              });
            }
          });
        });

        captionObserver.observe(captionContainer, {
          childList: true,
          subtree: true,
          characterData: true
        });
      }

      updateIndicator(true);
      console.log('TruthLens: Caption capture started');
      
      return { success: true };

    } catch (error) {
      console.error('TruthLens: Failed to start capture', error);
      return { success: false, error: error.message };
    }
  }

  // Stop capturing and return collected text
  async function stopCapture() {
    try {
      isCapturing = false;

      if (captionObserver) {
        captionObserver.disconnect();
        captionObserver = null;
      }

      updateIndicator(false);

      // Combine captured captions
      const capturedText = capturedCaptions.map(c => c.text).join(' ');
      
      // If we captured some live captions, use those
      if (capturedText.length > 50) {
        console.log('TruthLens: Returning captured captions');
        return {
          success: true,
          transcript: capturedText,
          method: 'live_capture'
        };
      }

      // Otherwise try to get the full transcript
      console.log('TruthLens: No live captions, getting full transcript');
      const result = await getTranscript();
      
      if (result.success) {
        return {
          success: true,
          transcript: result.transcript,
          method: 'full_transcript'
        };
      }

      // Last resort: get video title and description
      const videoInfo = getVideoInfo();
      if (videoInfo) {
        return {
          success: true,
          transcript: `${videoInfo.title}. ${videoInfo.description}`,
          method: 'video_info'
        };
      }

      return { success: false, error: 'No transcript available' };

    } catch (error) {
      console.error('TruthLens: Error stopping capture', error);
      return { success: false, error: error.message };
    }
  }

  // Get video title and description
  function getVideoInfo() {
    try {
      const title = document.querySelector('h1.ytd-video-primary-info-renderer, h1.style-scope.ytd-watch-metadata')?.textContent?.trim();
      const description = document.querySelector('#description-text, #description')?.textContent?.trim() || '';
      
      if (title) {
        return { title, description: description.substring(0, 500) };
      }
      return null;
    } catch {
      return null;
    }
  }

  // Check if we're on a YouTube video page
  function isYouTubeVideoPage() {
    return window.location.hostname.includes('youtube.com') && 
           window.location.pathname === '/watch';
  }

  // Add visual indicator when on YouTube
  function addYouTubeIndicator() {
    if (!isYouTubeVideoPage()) return;

    // Remove existing indicator
    const existing = document.getElementById('truthlens-yt-indicator');
    if (existing) existing.remove();

    const indicator = document.createElement('div');
    indicator.id = 'truthlens-yt-indicator';
    indicator.innerHTML = `
      <style>
        #truthlens-yt-indicator {
          position: fixed;
          bottom: 80px;
          right: 20px;
          z-index: 9999;
          background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
          border: 1px solid #4A90D9;
          border-radius: 8px;
          padding: 10px 14px;
          display: flex;
          align-items: center;
          gap: 10px;
          cursor: pointer;
          transition: all 0.3s ease;
          box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
          font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        }
        #truthlens-yt-indicator:hover {
          transform: translateY(-2px);
          box-shadow: 0 6px 16px rgba(74, 144, 217, 0.4);
          border-color: #6BB3F8;
        }
        #truthlens-yt-indicator .tl-icon {
          font-size: 20px;
        }
        #truthlens-yt-indicator .tl-text {
          color: white;
          font-size: 13px;
          font-weight: 500;
        }
        #truthlens-yt-indicator .tl-btn {
          background: #4A90D9;
          color: white;
          border: none;
          padding: 6px 12px;
          border-radius: 4px;
          font-size: 12px;
          cursor: pointer;
          font-weight: 500;
        }
        #truthlens-yt-indicator .tl-btn:hover {
          background: #6BB3F8;
        }
        #truthlens-yt-indicator.recording {
          border-color: #dc3545;
          animation: truthlens-pulse 1.5s infinite;
        }
        #truthlens-yt-indicator.recording .tl-btn {
          background: #dc3545;
        }
        @keyframes truthlens-pulse {
          0%, 100% { box-shadow: 0 4px 12px rgba(220, 53, 69, 0.3); }
          50% { box-shadow: 0 4px 24px rgba(220, 53, 69, 0.6); }
        }
      </style>
      <span class="tl-icon">🔍</span>
      <span class="tl-text">TruthLens</span>
      <button class="tl-btn" id="truthlens-analyze-btn">Analyze Video</button>
    `;

    indicator.querySelector('#truthlens-analyze-btn').addEventListener('click', async (e) => {
      e.stopPropagation();
      
      const btn = e.target;
      btn.textContent = 'Getting transcript...';
      btn.disabled = true;

      try {
        const result = await getTranscript();
        
        if (result.success && result.transcript) {
          // Send to popup/background for analysis
          chrome.runtime.sendMessage({
            action: 'analyzeText',
            text: result.transcript.substring(0, 3000), // Limit to 3000 chars
            source: 'youtube',
            videoId: getVideoId()
          });
          
          btn.textContent = '✓ Sent to TruthLens';
          setTimeout(() => {
            btn.textContent = 'Analyze Video';
            btn.disabled = false;
          }, 2000);
        } else {
          btn.textContent = 'No transcript found';
          setTimeout(() => {
            btn.textContent = 'Analyze Video';
            btn.disabled = false;
          }, 2000);
        }
      } catch (error) {
        console.error('TruthLens: Analysis error', error);
        btn.textContent = 'Error';
        setTimeout(() => {
          btn.textContent = 'Analyze Video';
          btn.disabled = false;
        }, 2000);
      }
    });

    document.body.appendChild(indicator);
  }

  // Update indicator during recording
  function updateIndicator(recording) {
    const indicator = document.getElementById('truthlens-yt-indicator');
    if (!indicator) return;

    if (recording) {
      indicator.classList.add('recording');
      indicator.querySelector('.tl-text').textContent = 'Recording...';
      indicator.querySelector('.tl-icon').textContent = '🔴';
      indicator.querySelector('.tl-btn').textContent = 'Stop & Analyze';
    } else {
      indicator.classList.remove('recording');
      indicator.querySelector('.tl-text').textContent = 'TruthLens';
      indicator.querySelector('.tl-icon').textContent = '🔍';
      indicator.querySelector('.tl-btn').textContent = 'Analyze Video';
    }
  }

  // Initialize when ready
  function init() {
    if (isYouTubeVideoPage()) {
      // Wait a bit for YouTube to load
      setTimeout(() => {
        addYouTubeIndicator();
        console.log('TruthLens: YouTube capture ready');
      }, 2000);
    }
  }

  // Handle navigation (YouTube uses SPA)
  let lastUrl = location.href;
  new MutationObserver(() => {
    const url = location.href;
    if (url !== lastUrl) {
      lastUrl = url;
      setTimeout(init, 1500);
    }
  }).observe(document.body, { subtree: true, childList: true });

  // Initialize
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
