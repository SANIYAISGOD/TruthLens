"""
Fact Checker Service - Enhanced Version
Uses AI to analyze and compare content with fetched article sources
"""

import re
import json
import logging
from typing import List, Dict, Any, Optional
from difflib import SequenceMatcher
import requests

from services.article_fetcher import ArticleFetcher
from services.text_preprocessor import TextPreprocessor

logger = logging.getLogger('TruthLens.FactChecker')


class FactChecker:
    """AI-powered fact-checking service with article comparison"""

    def __init__(self, groq_api_key: str = None):
        self.groq_api_key = groq_api_key
        self.groq_url = "https://api.groq.com/openai/v1/chat/completions"
        self.model = "llama-3.1-8b-instant"
        self.article_fetcher = ArticleFetcher()
        self.preprocessor = TextPreprocessor()

        # Reliable source domains (international and regional)
        self.reliable_sources = {
            # International wire services
            'reuters.com', 'apnews.com', 'afp.com',
            # Major international
            'bbc.com', 'bbc.co.uk', 'npr.org', 'nytimes.com', 'wsj.com',
            'washingtonpost.com', 'economist.com', 'theguardian.com',
            'bloomberg.com', 'ft.com', 'aljazeera.com',
            # US News
            'politico.com', 'thehill.com', 'axios.com', 'usatoday.com',
            'time.com', 'forbes.com', 'cnn.com', 'nbcnews.com', 'cbsnews.com',
            'abcnews.go.com', 'foxnews.com', 'newsweek.com',
            # Fact-checkers
            'snopes.com', 'politifact.com', 'factcheck.org',
            # European
            'euronews.com', 'dw.com', 'france24.com', 'irishtimes.com',
            # Indian sources
            'ndtv.com', 'indiatoday.in', 'hindustantimes.com', 'thehindu.com',
            'indianexpress.com', 'timesofindia.indiatimes.com', 'economictimes.indiatimes.com',
            'livemint.com', 'news18.com', 'firstpost.com',
            # Other regional
            'scmp.com', 'straitstimes.com', 'abc.net.au', 'cbc.ca', 'globalnews.ca'
        }

        logger.info(f"FactChecker initialized, Groq API: {'configured' if groq_api_key else 'not configured'}")

    def analyze(
        self,
        original_text: str,
        keywords: List[str],
        sources: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Perform comprehensive fact-check analysis with article content comparison"""
        logger.info(f"Starting analysis: {len(keywords)} keywords, {len(sources)} sources")

        # Step 1: Clean the input text
        cleaned = self.preprocessor.clean(original_text)
        clean_text = cleaned['cleaned_text']
        text_quality = cleaned['quality_score']

        logger.info(f"Input text quality: {text_quality}/100")

        # Step 2: Extract claims from original text
        claims = self._extract_claims(clean_text)
        logger.info(f"Extracted {len(claims)} claims")

        # Step 3: Fetch article content for top sources
        if sources:
            logger.info("Fetching article content...")
            sources_with_content = self.article_fetcher.fetch_articles(sources, max_articles=8)
            fetched_count = sum(1 for s in sources_with_content if s.get('content_fetched'))
            logger.info(f"Fetched content for {fetched_count} articles")
        else:
            sources_with_content = []

        # Step 4: Filter to relevant sources
        relevant_sources = self._filter_relevant_sources(clean_text, keywords, sources_with_content)
        logger.info(f"Found {len(relevant_sources)} relevant sources")

        # Step 5: Perform AI analysis with article content
        if self.groq_api_key:
            try:
                logger.info("Performing AI analysis with article comparison...")
                ai_result = self._ai_deep_analysis(clean_text, relevant_sources, keywords, claims)

                if ai_result and ai_result.get('verdict'):
                    logger.info(f"AI verdict: {ai_result.get('verdict')}, confidence: {ai_result.get('confidence')}")

                    # Add metadata
                    ai_result['claims'] = claims
                    ai_result['textQuality'] = text_quality
                    ai_result['sourceAnalysis'] = self._build_source_analysis(sources, relevant_sources)

                    # Ensure verdict matches confidence
                    ai_result = self._adjust_verdict(ai_result)

                    return ai_result

            except Exception as e:
                logger.error(f"AI analysis failed: {e}", exc_info=True)

        # Fallback to algorithmic analysis
        return self._algorithmic_analysis(clean_text, claims, relevant_sources, sources)

    def _ai_deep_analysis(
        self,
        text: str,
        sources: List[Dict[str, Any]],
        keywords: List[str],
        claims: List[Dict]
    ) -> Optional[Dict[str, Any]]:
        """Use Groq AI to deeply analyze content against source articles"""

        source_summary = self._build_source_summary(sources)
        num_sources = len(sources)

        prompt = f"""You are an expert fact-checker. Analyze the content and compare it against the news sources found.

CONTENT TO VERIFY:
{text[:2500]}

NEWS SOURCES FOUND ({num_sources} articles):
{source_summary}

VERDICT GUIDELINES - FOLLOW THESE STRICTLY:

1. "verified" (confidence 85-95): Multiple reliable sources report the SAME event/facts
2. "likely_true" (confidence 70-85): Sources cover the same topic and support the claims
3. "mixed" (confidence 50-70): Some support but also some contradictions or missing context
4. "likely_false" (confidence 30-50): Sources contradict the main claims
5. "suspicious" (confidence 20-40): Clear misinformation patterns or major contradictions
6. "unverified" (confidence 30-50): Cannot find any relevant sources about this topic

CRITICAL RULES:
- If {num_sources} sources are found, evaluate if they confirm the SPECIFIC claim.
- Related news about a person is NOT verification of a specific event unless the event is mentioned.
- "unverified" means NO source confirms the specific event, even if sources exist for the person.
- Verdict MUST be based on the provided source content ONLY.
- If sources report the same event, confidence should be 75-90 based on source reliability.

Provide your analysis as a JSON object ONLY (no markdown, no code blocks):
{{
    "verdict": "verified" or "likely_true" or "mixed" or "likely_false" or "suspicious" or "unverified",
    "confidence": number between 25-95,
    "summary": "2-3 sentence explanation",
    "findings": ["finding 1", "finding 2", "finding 3"],
    "sourceMatch": "strong" or "moderate" or "weak" or "none",
    "keyFactsConfirmed": ["confirmed fact 1", "confirmed fact 2"]
}}"""

        try:
            response = requests.post(
                self.groq_url,
                headers={
                    'Content-Type': 'application/json',
                    'Authorization': f'Bearer {self.groq_api_key}'
                },
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.2,
                    "max_tokens": 600
                },
                timeout=20
            )

            logger.info(f"Groq response status: {response.status_code}")

            if response.status_code == 200:
                data = response.json()
                text_response = data['choices'][0]['message']['content']
                logger.info(f"Groq raw response: {text_response[:500]}")

                # Clean and parse JSON
                text_response = text_response.strip()

                # Remove markdown code blocks if present
                if text_response.startswith('```'):
                    text_response = re.sub(r'^```(?:json)?\n?', '', text_response)
                    text_response = re.sub(r'\n?```$', '', text_response)

                # Try to find JSON in the response
                json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text_response, re.DOTALL)
                if json_match:
                    text_response = json_match.group(0)

                result = json.loads(text_response)
                return result
            else:
                logger.error(f"Groq API error: {response.status_code} - {response.text[:300]}")

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Groq response as JSON: {e}")
        except Exception as e:
            logger.error(f"Groq deep analysis error: {e}")

        return None

    def _build_source_summary(self, sources: List[Dict[str, Any]]) -> str:
        """Build a comprehensive summary of sources with content"""
        if not sources:
            return "No relevant news sources were found for this topic."

        parts = []

        for i, source in enumerate(sources[:8], 1):
            title = source.get('title', 'Unknown')
            domain = source.get('source', 'Unknown')
            content = source.get('content', '')
            reliability = source.get('reliability', 50)

            if reliability >= 80:
                rel_label = "highly reliable"
            elif reliability >= 60:
                rel_label = "reliable"
            else:
                rel_label = "mixed reliability"

            if content and len(content) > 100:
                excerpt = content[:600].strip()
                if len(content) > 600:
                    excerpt += "..."
            else:
                excerpt = "Content preview not available"

            parts.append(
                f"[Source {i}] ({rel_label})\n"
                f"Title: {title}\n"
                f"From: {domain}\n"
                f"Content: {excerpt}\n"
            )

        return '\n'.join(parts)

    def _filter_relevant_sources(
        self,
        text: str,
        keywords: List[str],
        sources: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Filter sources to only those relevant to the content"""
        if not sources:
            return []

        # Build keyword set
        keyword_set = set()
        for kw in keywords:
            keyword_set.add(kw.lower())
            for word in kw.lower().split():
                if len(word) > 3:
                    keyword_set.add(word)

        # Extract key words from text
        text_words = set(w.lower() for w in re.findall(r'\b[A-Za-z]+\b', text) if len(w) > 4)

        relevant = []

        for source in sources:
            title = source.get('title', '').lower()
            content = source.get('content', '').lower()

            title_words = set(re.findall(r'\b\w+\b', title))
            content_words = set(re.findall(r'\b\w+\b', content[:500]))

            keyword_match = len(keyword_set & title_words) + len(keyword_set & content_words) * 0.5
            text_overlap = len(text_words & title_words) + len(text_words & content_words) * 0.3

            reliability = source.get('reliability', 50)
            reliability_bonus = (reliability - 50) / 100

            relevance = keyword_match * 3 + text_overlap + reliability_bonus

            if relevance >= 2:
                source['relevance_score'] = relevance
                relevant.append(source)

        relevant.sort(key=lambda x: x.get('relevance_score', 0), reverse=True)

        if relevant:
            logger.info(f"Top relevant sources: {[s.get('title', '')[:40] for s in relevant[:3]]}")

        return relevant[:12]

    def _build_source_analysis(
        self,
        all_sources: List[Dict],
        relevant_sources: List[Dict]
    ) -> Dict[str, Any]:
        """Build source analysis metadata"""
        reliable_count = sum(
            1 for s in relevant_sources
            if self._is_reliable_source(s.get('source', ''))
        )

        fetched_count = sum(
            1 for s in relevant_sources
            if s.get('content_fetched')
        )

        avg_reliability = (
            sum(s.get('reliability', 50) for s in relevant_sources) / len(relevant_sources)
            if relevant_sources else 0
        )

        return {
            'totalSources': len(all_sources),
            'relevantSources': len(relevant_sources),
            'reliableSources': reliable_count,
            'sourcesWithContent': fetched_count,
            'averageReliability': round(avg_reliability, 1),
            'averageSimilarity': min(len(relevant_sources) / max(len(all_sources), 1) + 0.2, 1.0)
        }

    def _is_reliable_source(self, domain: str) -> bool:
        """Check if domain is a reliable source"""
        domain_lower = domain.lower().replace('www.', '')
        return any(rel in domain_lower for rel in self.reliable_sources)

    def _adjust_verdict(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Minimize post-processing to respect AI verdict"""
        # We trust the Groq AI verdict more than simple word counts
        # Only perform minor normalization
        
        verdict = result.get('verdict', 'unverified').lower().replace(' ', '_')
        result['verdict'] = verdict
        
        # Ensure confidence is within sensible bounds but don't force it up
        confidence = result.get('confidence', 50)
        
        # Ensure valid verdict string
        valid_verdicts = ['verified', 'likely_true', 'mixed', 'likely_false', 'suspicious', 'unverified']
        if verdict not in valid_verdicts:
            if 'true' in verdict: result['verdict'] = 'likely_true'
            elif 'false' in verdict or 'fake' in verdict: result['verdict'] = 'likely_false'
            else: result['verdict'] = 'unverified'

        return result

    def _algorithmic_analysis(
        self,
        text: str,
        claims: List[Dict],
        relevant_sources: List[Dict],
        all_sources: List[Dict]
    ) -> Dict[str, Any]:
        """Fallback algorithmic analysis"""
        logger.info("Using algorithmic analysis (AI unavailable)")

        if not relevant_sources:
            misinfo = self._check_misinformation_patterns(text)

            if misinfo['score'] > 0.5:
                return {
                    'verdict': 'suspicious',
                    'confidence': 35,
                    'summary': 'No relevant sources found and content shows potential misinformation patterns.',
                    'findings': ['No related news coverage found'] + misinfo.get('indicators', []),
                    'claims': claims,
                    'sourceAnalysis': self._build_source_analysis(all_sources, [])
                }
            else:
                return {
                    'verdict': 'unverified',
                    'confidence': 40,
                    'summary': 'Unable to find directly related news sources. The content could not be verified.',
                    'findings': ['No related news coverage found', 'No misinformation patterns detected'],
                    'claims': claims,
                    'sourceAnalysis': self._build_source_analysis(all_sources, [])
                }

        reliable_count = sum(1 for s in relevant_sources if self._is_reliable_source(s.get('source', '')))
        fetched_count = sum(1 for s in relevant_sources if s.get('content_fetched'))

        findings = [f"Found {len(relevant_sources)} related news articles"]

        if reliable_count > 0:
            findings.append(f"{reliable_count} article(s) from major news outlets")
        if fetched_count > 0:
            findings.append(f"Analyzed content from {fetched_count} articles")

        if len(relevant_sources) >= 5:
            verdict = 'verified'
            confidence = min(80 + reliable_count * 2, 92)
            summary = f"Verified by {len(relevant_sources)} news sources including {reliable_count} major outlets."
            findings.append("Multiple sources confirm this news event")
        elif len(relevant_sources) >= 3:
            verdict = 'likely_true'
            confidence = min(72 + reliable_count * 3, 85)
            summary = f"Supported by {len(relevant_sources)} news sources covering this topic."
        elif len(relevant_sources) >= 1:
            verdict = 'likely_true'
            confidence = 65
            summary = "Some related coverage found from news sources."
        else:
            verdict = 'unverified'
            confidence = 45
            summary = "Limited related coverage found. Full verification was not possible."

        misinfo = self._check_misinformation_patterns(text)
        if misinfo['score'] > 0.4:
            confidence = max(confidence - 10, 30)
            findings.extend(misinfo.get('indicators', [])[:2])

        return {
            'verdict': verdict,
            'confidence': confidence,
            'summary': summary,
            'findings': findings,
            'claims': claims,
            'sourceAnalysis': self._build_source_analysis(all_sources, relevant_sources)
        }

    def _extract_claims(self, text: str) -> List[Dict[str, str]]:
        """Extract verifiable claims from text"""
        claims = []
        sentences = re.split(r'[.!?]+', text)

        claim_patterns = [
            r'\b(is|are|was|were|will be|has|have|had)\b',
            r'\b(according to|reports|announced|stated|confirmed|said|claimed|revealed)\b',
            r'\b(\d+%|\d+ percent|millions?|billions?)\b',
        ]

        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) < 20:
                continue

            for pattern in claim_patterns:
                if re.search(pattern, sentence, re.IGNORECASE):
                    claims.append({
                        'text': sentence,
                        'type': self._classify_claim(sentence),
                        'verifiable': True
                    })
                    break

        if not claims and len(text) > 30:
            claims.append({
                'text': text[:200],
                'type': 'factual',
                'verifiable': True
            })

        return claims[:8]

    def _classify_claim(self, sentence: str) -> str:
        """Classify claim type"""
        sentence_lower = sentence.lower()

        if re.search(r'\d+%|\d+\s*(percent|million|billion)', sentence_lower):
            return 'statistical'
        if re.search(r'(said|stated|according to|announced)', sentence_lower):
            return 'quote'
        if re.search(r'(study|research|scientist|expert)', sentence_lower):
            return 'scientific'

        return 'factual'

    def _check_misinformation_patterns(self, text: str) -> Dict[str, Any]:
        """Check for misinformation patterns"""
        indicators = []
        score = 0.0
        text_lower = text.lower()

        sensational = [
            'shocking', 'unbelievable', "they don't want you to know",
            "mainstream media won't tell you", 'wake up', 'secret',
            'conspiracy', 'hoax', 'scam', 'exposed'
        ]
        sensational_count = sum(1 for word in sensational if word in text_lower)
        if sensational_count > 0:
            score += min(sensational_count * 0.15, 0.4)
            indicators.append("Sensationalist language detected")

        if re.search(r'\b(always|never|everyone|no one|absolutely|definitely)\b', text_lower):
            score += 0.15
            indicators.append("Uses absolute claims")

        caps_words = re.findall(r'\b[A-Z]{3,}\b', text)
        if len(caps_words) > 3:
            score += 0.1
            indicators.append("Excessive capitalization")

        return {
            'score': min(score, 1.0),
            'indicators': indicators
        }

    def quick_check(self, text: str, keywords: List[str]) -> Dict[str, Any]:
        """Quick check without full source analysis"""
        claims = self._extract_claims(text)
        misinfo = self._check_misinformation_patterns(text)

        if misinfo['score'] > 0.5:
            return {
                'verdict': 'suspicious',
                'confidence': 40,
                'summary': 'Content shows patterns common in misinformation.',
                'claims': claims[:3],
                'indicators': misinfo['indicators'],
                'needsVerification': True
            }
        else:
            return {
                'verdict': 'unverified',
                'confidence': 50,
                'summary': 'Quick check completed. Full analysis recommended.',
                'claims': claims[:3],
                'needsVerification': True
            }
