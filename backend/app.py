"""
TruthLens Backend Server
AI-powered fact-checking and news analysis API
"""

import os
import re
import json
import hashlib
import tempfile
import logging
import urllib.parse
from datetime import datetime
from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS
import requests
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('TruthLens')

# Load environment variables
load_dotenv()

app = Flask(__name__, static_folder='static', template_folder='templates')
CORS(app)

# Configuration
GROQ_API_KEY = os.getenv('GROQ_API_KEY', '')
GROQ_MODEL = "llama-3.1-8b-instant"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GDELT_API_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
WHISPER_MODEL = os.getenv('WHISPER_MODEL', 'base')

# Import services
from services.keyword_extractor import KeywordExtractor
from services.gdelt_service import GDELTService
from services.fact_checker import FactChecker
from services.bias_analyzer import BiasAnalyzer
from services.transcription_service import TranscriptionService
from services.analysis_storage import AnalysisStorage
from services.text_preprocessor import TextPreprocessor
from services.article_fetcher import ArticleFetcher

# Initialize services
text_preprocessor = TextPreprocessor()
keyword_extractor = KeywordExtractor(groq_api_key=GROQ_API_KEY)
gdelt_service = GDELTService()
article_fetcher = ArticleFetcher()
fact_checker = FactChecker(groq_api_key=GROQ_API_KEY)
bias_analyzer = BiasAnalyzer(groq_api_key=GROQ_API_KEY)
transcription_service = TranscriptionService(model_name=WHISPER_MODEL)
analysis_storage = AnalysisStorage()


@app.route('/')
def home():
    """Render home page"""
    return render_template('index.html')


@app.route('/analysis/<analysis_id>')
def analysis_page(analysis_id):
    """Render detailed analysis page"""
    analysis = analysis_storage.get_analysis(analysis_id)
    if not analysis:
        return render_template('404.html'), 404
    return render_template('analysis.html', analysis=analysis)


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'services': {
            'groq': bool(GROQ_API_KEY),
            'gdelt': True,
            'whisper': transcription_service.is_available()
        }
    })


@app.route('/api/transcribe', methods=['POST'])
def transcribe_audio():
    """Transcribe audio using Whisper"""
    try:
        if 'audio' not in request.files:
            return jsonify({'error': 'No audio file provided'}), 400

        audio_file = request.files['audio']

        with tempfile.NamedTemporaryFile(delete=False, suffix='.webm') as temp_file:
            audio_file.save(temp_file.name)
            temp_path = temp_file.name

        try:
            transcription = transcription_service.transcribe(temp_path)
            return jsonify({
                'success': True,
                'transcription': transcription['text'],
                'language': transcription.get('language', 'en'),
                'duration': transcription.get('duration', 0)
            })
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/extract-keywords', methods=['POST'])
def extract_keywords():
    """Extract keywords from text with text cleaning"""
    try:
        data = request.get_json()
        logger.info(f"[KEYWORDS] Received request with data keys: {list(data.keys()) if data else 'None'}")

        text = data.get('text', '')
        logger.info(f"[KEYWORDS] Original text length: {len(text)}")

        if not text or len(text) < 10:
            logger.warning("[KEYWORDS] Text too short")
            return jsonify({'error': 'Text too short'}), 400

        cleaned = text_preprocessor.clean(text)
        logger.info(f"[KEYWORDS] Text quality: {cleaned['quality_score']}, cleaned length: {cleaned['cleaned_length']}")

        keywords = keyword_extractor.extract(cleaned['cleaned_text'])
        logger.info(f"[KEYWORDS] Extracted queries: {keywords.get('keywords', [])}")

        return jsonify({
            'success': True,
            'keywords': keywords['keywords'],
            'entities': keywords.get('entities', []),
            'topics': keywords.get('key_words', []),
            'textQuality': cleaned['quality_score'],
            'isGarbled': cleaned['is_garbled'],
            'queryType': keywords.get('query_type', 'unknown')
        })

    except Exception as e:
        logger.error(f"[KEYWORDS] Error: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/search-sources', methods=['POST'])
def search_sources():
    """Search for related articles using GDELT API"""
    try:
        data = request.get_json()
        keywords = data.get('keywords', [])
        logger.info(f"[SOURCES] Searching for keywords: {keywords}")

        if not keywords:
            logger.warning("[SOURCES] No keywords provided")
            return jsonify({'error': 'No keywords provided'}), 400

        articles = gdelt_service.search(keywords)
        logger.info(f"[SOURCES] Found {len(articles)} articles")

        if articles:
            logger.info(f"[SOURCES] First article: {articles[0].get('title', 'No title')}")

        return jsonify({
            'success': True,
            'articles': articles,
            'total': len(articles)
        })

    except Exception as e:
        logger.error(f"[SOURCES] Error: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/analyze', methods=['POST'])
def analyze_content():
    """Perform full fact-check analysis"""
    try:
        data = request.get_json()
        logger.info(f"[ANALYZE] Received request with data keys: {list(data.keys()) if data else 'None'}")

        original_text = data.get('originalText', '')
        keywords = data.get('keywords', [])
        sources = data.get('sources', [])

        logger.info(f"[ANALYZE] Text length: {len(original_text)}, Keywords: {len(keywords)}, Sources: {len(sources)}")

        if not original_text:
            logger.warning("[ANALYZE] No text provided")
            return jsonify({'error': 'No text provided'}), 400

        logger.info("[ANALYZE] Starting fact-check analysis...")
        result = fact_checker.analyze(original_text, keywords, sources)
        logger.info(f"[ANALYZE] Analysis result: verdict={result.get('verdict')}, confidence={result.get('confidence')}")

        analysis_id = hashlib.md5(
            f"{original_text[:100]}{datetime.utcnow().isoformat()}".encode()
        ).hexdigest()[:12]

        result['analysisId'] = analysis_id
        result['timestamp'] = datetime.utcnow().isoformat()

        analysis_storage.save_analysis(analysis_id, {
            'originalText': original_text,
            'keywords': keywords,
            'sources': sources,
            **result
        })

        logger.info(f"[ANALYZE] Analysis saved with ID: {analysis_id}")
        return jsonify(result)

    except Exception as e:
        logger.error(f"[ANALYZE] Error: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/quick-check', methods=['POST'])
def quick_check():
    """Perform quick fact-check without full analysis"""
    try:
        data = request.get_json()
        logger.info(f"[QUICK-CHECK] Received request")

        text = data.get('text', '')
        keywords = data.get('keywords', [])

        logger.info(f"[QUICK-CHECK] Text length: {len(text)}, Keywords: {keywords}")

        if not text:
            logger.warning("[QUICK-CHECK] No text provided")
            return jsonify({'error': 'No text provided'}), 400

        result = fact_checker.quick_check(text, keywords)
        logger.info(f"[QUICK-CHECK] Result: {result.get('verdict')}")

        return jsonify(result)

    except Exception as e:
        logger.error(f"[QUICK-CHECK] Error: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/check-bias', methods=['POST'])
def check_bias():
    """Analyze political bias in text"""
    try:
        data = request.get_json()
        logger.info(f"[BIAS] Received request")

        text = data.get('text', '')
        logger.info(f"[BIAS] Text length: {len(text)}")

        if not text:
            logger.warning("[BIAS] No text provided")
            return jsonify({'error': 'No text provided'}), 400

        bias_result = bias_analyzer.analyze(text)
        logger.info(f"[BIAS] Result: leaning={bias_result.get('leaning')}, position={bias_result.get('position')}")

        return jsonify({
            'success': True,
            'bias': bias_result
        })

    except Exception as e:
        logger.error(f"[BIAS] Error: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/summarize', methods=['POST'])
def summarize_articles():
    """Summarize multiple articles"""
    try:
        data = request.get_json()
        articles = data.get('articles', [])

        if not articles:
            return jsonify({'error': 'No articles provided'}), 400

        summary = fact_checker.summarize_sources(articles)

        return jsonify({
            'success': True,
            'summary': summary
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/verify', methods=['POST'])
def verify_claim():
    """
    Simple one-shot fact verification endpoint.
    Expects: JSON { "text": "..." }
    Returns: JSON { "verdict": "...", "reasoning": "...", "articles": [...] }
    """
    try:
        data = request.get_json()
        if not data or 'text' not in data:
            return jsonify({"error": "No text provided"}), 400

        text = data['text']
        logger.info(f"[VERIFY] Analyzing: {text[:80]}...")

        groq_headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {GROQ_API_KEY}'
        }

        # 1. Generate search queries using Groq
        potential_queries = []
        if GROQ_API_KEY:
            try:
                query_prompt = f"""Extract 2 search queries to find news about this claim. Return ONLY queries separated by semicolon.

Claim: "{text}"

Example output: Marco Rubio Greenland; Secretary of State talks"""

                resp = requests.post(
                    GROQ_URL,
                    headers=groq_headers,
                    json={
                        "model": GROQ_MODEL,
                        "messages": [{"role": "user", "content": query_prompt}],
                        "temperature": 0.3,
                        "max_tokens": 100
                    },
                    timeout=10
                )
                if resp.status_code == 200:
                    raw = resp.json()['choices'][0]['message']['content']
                    potential_queries = [q.strip() for q in raw.split(';') if q.strip()]
                    logger.info(f"[VERIFY] AI queries: {potential_queries}")
            except Exception as e:
                logger.warning(f"[VERIFY] Groq query extraction failed: {e}")

        # Fallback keyword extraction
        stopwords = {'the', 'is', 'at', 'which', 'on', 'in', 'and', 'or', 'of', 'to',
                     'a', 'an', 'that', 'we', 'are', 'was', 'were', 'will', 'would',
                     'be', 'been', 'told', 'said'}
        words = [w for w in text.split() if w.lower() not in stopwords and len(w) > 3]
        fallback_query = " ".join(words[:5])
        potential_queries.append(fallback_query)
        potential_queries = list(dict.fromkeys(potential_queries))

        # 2. Search GDELT
        articles = []
        for query in potential_queries:
            if not query:
                continue
            encoded_query = urllib.parse.quote(query)
            gdelt_url = (
                f"https://api.gdeltproject.org/api/v2/doc/doc"
                f"?query={encoded_query}&mode=artlist&format=json&maxrecords=5&timespan=3months"
            )
            try:
                logger.info(f"[VERIFY] GDELT query: {query}")
                g_resp = requests.get(gdelt_url, timeout=10)
                if g_resp.status_code == 200:
                    current_articles = g_resp.json().get('articles', [])
                    if current_articles:
                        articles = current_articles
                        logger.info(f"[VERIFY] Found {len(articles)} articles")
                        break
            except Exception as e:
                logger.warning(f"[VERIFY] GDELT failed: {e}")

        # 3. Verify with Groq
        article_context = "\n".join([
            f"- {a.get('title', 'No title')} ({a.get('domain', 'unknown')})"
            for a in articles[:5]
        ]) if articles else "No related articles found."

        result = {"verdict": "UNVERIFIED", "reasoning": "Could not verify claim.", "confidence": 30}

        if GROQ_API_KEY:
            try:
                verification_prompt = f"""You are a Fact-Checker. Analyze this claim against the articles found.

CLAIM: "{text}"

RELATED ARTICLES:
{article_context}

INSTRUCTIONS:
- If articles confirm the claim, verdict is TRUE
- If articles contradict the claim, verdict is FALSE
- If no clear evidence, verdict is UNVERIFIED
- Be concise in reasoning

Return JSON only:
{{"verdict": "TRUE"|"FALSE"|"UNVERIFIED", "reasoning": "brief explanation", "confidence": 0-100}}"""

                verify_resp = requests.post(
                    GROQ_URL,
                    headers=groq_headers,
                    json={
                        "model": GROQ_MODEL,
                        "messages": [{"role": "user", "content": verification_prompt}],
                        "temperature": 0.2,
                        "max_tokens": 200
                    },
                    timeout=15
                )
                if verify_resp.status_code == 200:
                    raw = verify_resp.json()['choices'][0]['message']['content'].strip()
                    # Strip markdown code fences if present
                    raw = re.sub(r'^```(?:json)?\n?', '', raw)
                    raw = re.sub(r'\n?```$', '', raw)
                    result = json.loads(raw)
                    logger.info(f"[VERIFY] Result: {result.get('verdict')}, confidence: {result.get('confidence')}")
            except Exception as e:
                logger.error(f"[VERIFY] Groq verification failed: {e}")

        return jsonify({
            "verdict": result.get("verdict", "UNVERIFIED"),
            "reasoning": result.get("reasoning", "No reasoning provided"),
            "confidence": result.get("confidence", 50),
            "articles": [
                {'title': a.get('title'), 'url': a.get('url'), 'source': a.get('domain')}
                for a in articles[:3]
            ]
        })

    except Exception as e:
        logger.error(f"[VERIFY] Error: {str(e)}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route('/api/history', methods=['GET'])
def get_history():
    """Get analysis history"""
    try:
        limit = request.args.get('limit', 20, type=int)
        analyses = analysis_storage.get_recent(limit)
        return jsonify({
            'success': True,
            'analyses': analyses
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/icons/<path:filename>')
def serve_icon(filename):
    return send_from_directory('static/icons', filename)


if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('FLASK_DEBUG', 'True').lower() == 'true'

    print(f"""
    ╔═══════════════════════════════════════════════════════════╗
    ║                    TruthLens Backend                       ║
    ║                 AI-Powered Fact Checking                   ║
    ╠═══════════════════════════════════════════════════════════╣
    ║  Server running at: http://localhost:{port}                 ║
    ║  Groq API: {'Connected' if GROQ_API_KEY else 'Not configured'}                                  ║
    ║  Model: {GROQ_MODEL}                      ║
    ║  GDELT API: Connected                                      ║
    ║  Whisper: {'Available' if transcription_service.is_available() else 'Not available'}                                 ║
    ╚═══════════════════════════════════════════════════════════╝
    """)

    app.run(host='0.0.0.0', port=port, debug=debug)
