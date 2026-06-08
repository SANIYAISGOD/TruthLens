# TruthLens 🔍

**AI-Powered Fact-Checking Browser Extension**

TruthLens is a comprehensive fact-checking solution that helps users verify news content, detect misinformation, and understand political bias. It combines a Chrome browser extension with a powerful Python backend to analyze text and audio content.

![TruthLens Banner](extension/icons/icon128.png)

## ✨ Features

### 🔍 Fact Verification
- Cross-reference news claims against the GDELT global news database
- Compare content with articles from thousands of news sources
- Get confidence scores based on source reliability and claim verification

### ⚖️ Bias Detection
- Analyze political leaning (Left ↔ Center ↔ Right)
- Identify bias indicators in language and framing
- Understand tone and objectivity of content

### 🎙️ Audio Analysis (YouTube)
- Capture audio from YouTube videos
- Transcribe using OpenAI Whisper
- Analyze transcribed content for facts and bias

### 📝 Text Analysis
- Select any text on a webpage to analyze
- Paste text directly into the extension
- Get instant fact-check results

### 📊 Detailed Reports
- Full analysis reports on a dedicated webpage
- Shareable links for analysis results
- Historical tracking of your fact-checks

## 🚀 Quick Start

### Prerequisites
- Python 3.9+
- Google Chrome browser
- (Optional) FFmpeg for audio processing
- (Optional) Gemini API key for enhanced AI analysis

### Backend Setup

1. **Clone the repository**
   ```bash
   cd TruthLens/backend
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   
   # Windows
   venv\Scripts\activate
   
   # macOS/Linux
   source venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env and add your Gemini API key
   ```

5. **Run the server**
   ```bash
   python app.py
   ```
   
   The server will start at `http://localhost:5000`

### Extension Setup

1. **Open Chrome Extensions**
   - Navigate to `chrome://extensions/`
   - Enable "Developer mode" (toggle in top right)

2. **Load the extension**
   - Click "Load unpacked"
   - Select the `TruthLens/extension` folder

3. **Configure the extension**
   - Click the TruthLens icon in your toolbar
   - Go to Settings (⚙️)
   - Ensure API URL is `http://localhost:5000`

## 📖 Usage

### Analyzing Selected Text
1. Select any text on a webpage
2. A TruthLens tooltip will appear
3. Click "Fact Check" for full analysis or "Quick Check" for instant results

### Using the Extension Popup
1. Click the TruthLens icon in your toolbar
2. Paste text in the Text tab
3. Click "Analyze Text"
4. View results including verdict, confidence, and bias

### Analyzing YouTube Audio
1. Navigate to any YouTube video
2. Open the TruthLens extension
3. Go to the Audio tab
4. Click "Start Capturing Audio"
5. Let the video play for desired duration
6. Click "Stop Capture" then "Analyze Transcription"

### Viewing Full Reports
- After analysis, click "View Full Analysis Report"
- Share the report link with others
- Print reports for offline reference

## 🔧 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check |
| `/api/transcribe` | POST | Transcribe audio file |
| `/api/extract-keywords` | POST | Extract keywords from text |
| `/api/search-sources` | POST | Search GDELT for sources |
| `/api/analyze` | POST | Full fact-check analysis |
| `/api/quick-check` | POST | Quick fact-check |
| `/api/check-bias` | POST | Analyze political bias |
| `/api/summarize` | POST | Summarize articles |
| `/analysis/<id>` | GET | View analysis report |

## 🏗️ Project Structure

```
TruthLens/
├── extension/                 # Chrome Extension
│   ├── manifest.json          # Extension manifest
│   ├── popup/                 # Popup UI
│   │   ├── popup.html
│   │   ├── popup.css
│   │   └── popup.js
│   ├── background/            # Service worker
│   │   └── background.js
│   ├── content/               # Content scripts
│   │   ├── content.js
│   │   ├── content.css
│   │   └── youtube-capture.js
│   └── icons/                 # Extension icons
│
├── backend/                   # Python Backend
│   ├── app.py                 # Flask application
│   ├── requirements.txt       # Python dependencies
│   ├── .env.example          # Environment template
│   ├── services/             # Core services
│   │   ├── keyword_extractor.py
│   │   ├── gdelt_service.py
│   │   ├── fact_checker.py
│   │   ├── bias_analyzer.py
│   │   ├── transcription_service.py
│   │   └── analysis_storage.py
│   ├── templates/            # HTML templates
│   │   ├── index.html
│   │   ├── analysis.html
│   │   └── 404.html
│   ├── static/               # Static assets
│   │   ├── css/
│   │   └── js/
│   └── data/                 # Database storage
│
└── README.md
```

## 🔑 API Keys

### Gemini API (Recommended)
1. Go to [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Create an API key
3. Add to your `.env` file: `GEMINI_API_KEY=your_key`

### GDELT API
- No API key required
- Free access to the GDELT Full Text Search API
- More info: [GDELT Documentation](https://blog.gdeltproject.org/announcing-the-gdelt-full-text-search-api/)

## 🧠 How It Works

### Fact-Checking Process

1. **Keyword Extraction**
   - Algorithmic extraction using TF analysis
   - AI-enhanced extraction with Gemini (if configured)
   - Named entity recognition

2. **Source Search**
   - Query GDELT's global news database
   - Retrieve related articles from multiple sources
   - Assess source reliability

3. **Claim Comparison**
   - Extract verifiable claims from input
   - Compare with source article content
   - Calculate similarity and verification scores

4. **Verdict Generation**
   - Combine algorithmic and AI analysis
   - Generate confidence score
   - Provide detailed findings

### Bias Detection

1. **Keyword Analysis**
   - Check for left/right leaning indicators
   - Identify framing patterns

2. **Tone Analysis**
   - Measure emotional intensity
   - Assess objectivity level

3. **AI Enhancement**
   - Deep analysis with Gemini
   - Contextual bias detection

## ⚠️ Limitations

- Fact-checking is probabilistic, not definitive
- Bias detection is based on language patterns
- Audio capture requires YouTube video page
- GDELT coverage may vary by topic/region
- AI analysis quality depends on API availability

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## 📄 License

MIT License - See LICENSE file for details

## 🙏 Acknowledgments

- [GDELT Project](https://www.gdeltproject.org/) for the news database API
- [OpenAI Whisper](https://github.com/openai/whisper) for audio transcription
- [Google Gemini](https://ai.google.dev/) for AI analysis
- The open-source community

---

**Made with ❤️ for fighting misinformation**

*Note: TruthLens is a tool to assist with fact-checking, not a replacement for critical thinking and journalistic verification.*
