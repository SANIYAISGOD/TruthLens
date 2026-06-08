// TruthLens Main JavaScript

document.addEventListener('DOMContentLoaded', function() {
    const analyzeBtn = document.getElementById('analyze-btn');
    const newsInput = document.getElementById('news-input');
    const resultsSection = document.getElementById('results-section');

    if (analyzeBtn) {
        analyzeBtn.addEventListener('click', async function() {
            const text = newsInput.value.trim();
            
            if (text.length < 10) {
                alert('Please enter at least 10 characters to analyze.');
                return;
            }

            analyzeBtn.disabled = true;
            analyzeBtn.innerHTML = '<span class="spinner">⏳</span> Analyzing...';

            try {
                // Step 1: Extract keywords
                const keywordsRes = await fetch('/api/extract-keywords', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ text })
                });
                const keywordsData = await keywordsRes.json();

                // Step 2: Search sources
                const sourcesRes = await fetch('/api/search-sources', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ keywords: keywordsData.keywords })
                });
                const sourcesData = await sourcesRes.json();

                // Step 3: Analyze
                const analysisRes = await fetch('/api/analyze', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        originalText: text,
                        keywords: keywordsData.keywords,
                        sources: sourcesData.articles
                    })
                });
                const analysisData = await analysisRes.json();

                // Step 4: Check bias
                const biasRes = await fetch('/api/check-bias', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ text })
                });
                const biasData = await biasRes.json();

                // Redirect to analysis page
                if (analysisData.analysisId) {
                    window.location.href = `/analysis/${analysisData.analysisId}`;
                } else {
                    // Display inline results
                    displayResults({
                        ...analysisData,
                        bias: biasData.bias,
                        keywords: keywordsData.keywords,
                        sources: sourcesData.articles
                    });
                }

            } catch (error) {
                console.error('Analysis error:', error);
                alert('Analysis failed. Please try again.');
            } finally {
                analyzeBtn.disabled = false;
                analyzeBtn.innerHTML = '<span>🔍</span> Analyze';
            }
        });
    }

    function displayResults(results) {
        resultsSection.classList.remove('hidden');
        
        let verdictClass = 'unverified';
        let verdictIcon = '?';
        let verdictText = 'Unverified';

        switch (results.verdict?.toLowerCase()) {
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
                verdictClass = 'mixed';
                verdictIcon = '⚠';
                verdictText = 'Mixed';
                break;
        }

        resultsSection.innerHTML = `
            <div class="card verdict-card verdict-${verdictClass}">
                <div class="verdict-header">
                    <div class="verdict-icon">${verdictIcon}</div>
                    <div class="verdict-info">
                        <h2 class="verdict-label">${verdictText}</h2>
                        <p class="confidence">Confidence: ${results.confidence}%</p>
                    </div>
                </div>
            </div>
            
            <div class="card">
                <h3>📝 Summary</h3>
                <p>${results.summary}</p>
            </div>
            
            ${results.findings ? `
            <div class="card">
                <h3>🔎 Key Findings</h3>
                <ul class="findings-list">
                    ${results.findings.map(f => `<li>${f}</li>`).join('')}
                </ul>
            </div>
            ` : ''}
            
            ${results.analysisId ? `
            <div class="card" style="text-align: center;">
                <a href="/analysis/${results.analysisId}" class="primary-btn">
                    📊 View Full Analysis Report
                </a>
            </div>
            ` : ''}
        `;

        resultsSection.scrollIntoView({ behavior: 'smooth' });
    }
});
