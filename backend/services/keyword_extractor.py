"""
Keyword/Query Extraction Service - Enhanced Version
Uses AI to generate optimal search queries from cleaned input text
"""

import re
import logging
from typing import Dict, List, Any
import requests
from services.text_preprocessor import TextPreprocessor

logger = logging.getLogger('TruthLens.KeywordExtractor')


class KeywordExtractor:
    """Generate search queries using AI for better news article matching"""
    
    def __init__(self, groq_api_key: str = None):
        self.groq_api_key = groq_api_key
        self.groq_url = "https://api.groq.com/openai/v1/chat/completions"
        self.model = "llama-3.1-8b-instant"
        self.preprocessor = TextPreprocessor()
        logger.info(f"KeywordExtractor initialized, Groq: {'configured' if groq_api_key else 'not configured'}")
    
    def extract(self, text: str) -> Dict[str, Any]:
        """Generate search queries from input text using AI"""
        logger.info(f"Generating search queries from text of length {len(text)}")
        
        # Step 1: Clean the input text (remove repetitions, garbled content)
        cleaned = self.preprocessor.clean(text)
        clean_text = cleaned['cleaned_text']
        quality_score = cleaned['quality_score']
        
        logger.info(f"Text cleaned: quality={quality_score}, original={len(text)}, cleaned={len(clean_text)}")
        
        if not clean_text or len(clean_text) < 20:
            logger.warning("Cleaned text too short")
            return self._fallback_extraction(text)
        
        # Step 2: Extract key content
        key_content = self.preprocessor.extract_key_content(text)
        
        # Step 3: Try AI-powered query generation
        if self.groq_api_key:
            try:
                result = self._ai_generate_queries(clean_text, key_content)
                if result and result.get('keywords'):
                    logger.info(f"AI generated queries: {result.get('keywords')}")
                    result['quality_score'] = quality_score
                    result['is_garbled'] = cleaned['is_garbled']
                    return result
            except Exception as e:
                logger.error(f"AI query generation failed: {e}")
        
        # Fallback to algorithmic extraction
        return self._fallback_extraction(clean_text)
    
    def _ai_generate_queries(self, text: str, key_content: Dict) -> Dict[str, Any]:
        """Use Groq to generate optimal search queries"""

        entities = key_content.get('entities', [])
        key_words = key_content.get('key_words', [])

        entity_hint = f"Entities found: {', '.join(entities[:5])}" if entities else ""
        keyword_hint = f"Key words: {', '.join(key_words[:8])}" if key_words else ""

        prompt = f"""Analyze this news text and generate 4 different search queries to find related news articles.

TEXT:
"{text[:2000]}"

{entity_hint}
{keyword_hint}

INSTRUCTIONS:
Generate 4 specific search queries that would find news articles about this exact topic:

1. MAIN TOPIC: Combine the main subject with the key action/event (e.g., "UK EU trade deal tariff cuts")
2. SPECIFIC: Use exact names of people, places, organizations mentioned (e.g., "Brexit agreement 2024")
3. ALTERNATIVE: Use different but related terms (e.g., "Britain Europe trade agreement")
4. BROADER: A more general topic query (e.g., "UK trade negotiations")

Return ONLY the 4 queries separated by semicolons (;). No numbering, no explanations.
Focus on: what happened, who was involved, and where/when.

Example output format:
UK EU trade deal tariff; Brexit agreement security partnership; Britain Europe trade; post-Brexit negotiations"""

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
                    "temperature": 0.3,
                    "max_tokens": 200
                },
                timeout=12
            )

            if response.status_code == 200:
                data = response.json()
                text_response = data['choices'][0]['message']['content'].strip()
                logger.info(f"Groq raw response: {text_response}")

                queries = [q.strip() for q in text_response.split(';') if q.strip()]

                cleaned_queries = []
                for q in queries:
                    q = re.sub(r'^\d+[.\)]\s*', '', q).strip()
                    if len(q) > 3 and len(q) < 100:
                        cleaned_queries.append(q)

                if entities and len(cleaned_queries) < 4:
                    entity_query = ' '.join(entities[:3])
                    if entity_query not in cleaned_queries:
                        cleaned_queries.append(entity_query)

                cleaned_queries = cleaned_queries[:5]

                return {
                    'keywords': cleaned_queries,
                    'entities': entities,
                    'key_words': key_words,
                    'query_type': 'ai_generated'
                }
            else:
                logger.error(f"Groq API error: {response.status_code} - {response.text[:200]}")

        except Exception as e:
            logger.error(f"Groq query generation error: {e}")

        return None
    
    def _fallback_extraction(self, text: str) -> Dict[str, Any]:
        """Fallback extraction without AI"""
        logger.info("Using fallback keyword extraction")
        
        # Get key content
        key_content = self.preprocessor.extract_key_content(text)
        entities = key_content.get('entities', [])
        key_words = key_content.get('key_words', [])
        
        queries = []
        
        # Query 1: First two entities combined
        if len(entities) >= 2:
            queries.append(f"{entities[0]} {entities[1]}")
        elif entities:
            queries.append(entities[0])
        
        # Query 2: Mix of entities and key words
        mixed = entities[:2] + key_words[:3]
        if mixed:
            queries.append(' '.join(mixed[:4]))
        
        # Query 3: Just key words
        if key_words:
            queries.append(' '.join(key_words[:5]))
        
        # Query 4: Extract from first sentence
        first_sentence = self._extract_first_sentence(text)
        if first_sentence:
            # Take important words from first sentence
            words = first_sentence.split()
            important = [w for w in words if len(w) > 4 and w[0].isupper()]
            if important:
                queries.append(' '.join(important[:4]))
        
        # Remove duplicates
        seen = set()
        unique_queries = []
        for q in queries:
            q_lower = q.lower()
            if q_lower not in seen and len(q) > 3:
                seen.add(q_lower)
                unique_queries.append(q)
        
        return {
            'keywords': unique_queries[:4],
            'entities': entities,
            'key_words': key_words,
            'query_type': 'fallback'
        }
    
    def _extract_first_sentence(self, text: str) -> str:
        """Extract the first meaningful sentence from text"""
        # Split by sentence endings
        sentences = re.split(r'[.!?]+', text)
        
        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) > 20:
                return sentence
        
        return ''
    
    def get_topic_summary(self, text: str) -> str:
        """Get a brief topic summary for display"""
        # Clean text
        cleaned = self.preprocessor.clean(text)
        clean_text = cleaned['cleaned_text']
        
        # Extract first sentence
        first_sentence = self._extract_first_sentence(clean_text)
        
        if len(first_sentence) > 150:
            return first_sentence[:147] + '...'
        
        return first_sentence or clean_text[:150]
