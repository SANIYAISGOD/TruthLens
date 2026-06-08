"""
Text Preprocessor Service
Cleans and normalizes input text, especially garbled transcriptions
"""

import re
import logging
from typing import Dict, Any, List, Tuple

logger = logging.getLogger('TruthLens.TextPreprocessor')


class TextPreprocessor:
    """Clean and normalize text input, especially garbled transcriptions"""
    
    def __init__(self):
        self.min_word_length = 2
        self.max_repeat_ratio = 0.3  # If more than 30% of text is repeated, it's garbled
    
    def clean(self, text: str) -> Dict[str, Any]:
        """
        Clean and normalize text, removing repetitions and artifacts
        
        Returns:
            dict with 'cleaned_text', 'quality_score', 'is_garbled', 'issues'
        """
        if not text or len(text.strip()) < 10:
            return {
                'cleaned_text': text or '',
                'quality_score': 0,
                'is_garbled': True,
                'issues': ['Text too short']
            }
        
        original_length = len(text)
        issues = []
        
        # Step 1: Basic cleanup
        text = self._normalize_whitespace(text)
        
        # Step 2: Remove repeated words (stuttering from bad transcription)
        text, word_repeats = self._remove_word_repetitions(text)
        if word_repeats > 5:
            issues.append(f'Removed {word_repeats} repeated words')
        
        # Step 3: Remove repeated phrases
        text, phrase_repeats = self._remove_phrase_repetitions(text)
        if phrase_repeats > 0:
            issues.append(f'Removed {phrase_repeats} repeated phrases')
        
        # Step 4: Remove partial sentence repetitions
        text = self._remove_partial_repetitions(text)
        
        # Step 5: Fix punctuation issues
        text = self._fix_punctuation(text)
        
        # Step 6: Final cleanup
        text = self._normalize_whitespace(text)
        
        # Calculate quality score
        cleaned_length = len(text)
        reduction_ratio = 1 - (cleaned_length / original_length) if original_length > 0 else 0
        
        # Quality score based on how much we had to clean
        if reduction_ratio > 0.5:
            quality_score = 30  # Very garbled
            is_garbled = True
        elif reduction_ratio > 0.3:
            quality_score = 50  # Moderately garbled
            is_garbled = True
        elif reduction_ratio > 0.15:
            quality_score = 70  # Slightly garbled
            is_garbled = False
        else:
            quality_score = 90  # Good quality
            is_garbled = False
        
        logger.info(f"Text cleaned: {original_length} -> {cleaned_length} chars, quality: {quality_score}")
        
        return {
            'cleaned_text': text,
            'quality_score': quality_score,
            'is_garbled': is_garbled,
            'issues': issues,
            'original_length': original_length,
            'cleaned_length': cleaned_length
        }
    
    def _normalize_whitespace(self, text: str) -> str:
        """Normalize all whitespace to single spaces"""
        text = re.sub(r'\s+', ' ', text)
        return text.strip()
    
    def _remove_word_repetitions(self, text: str) -> Tuple[str, int]:
        """Remove consecutive repeated words (e.g., 'the the the' -> 'the')"""
        words = text.split()
        cleaned_words = []
        repeat_count = 0
        
        i = 0
        while i < len(words):
            word = words[i]
            
            # Count how many times this word repeats consecutively
            consecutive = 1
            while i + consecutive < len(words) and words[i + consecutive].lower() == word.lower():
                consecutive += 1
            
            cleaned_words.append(word)
            if consecutive > 1:
                repeat_count += consecutive - 1
            
            i += consecutive
        
        return ' '.join(cleaned_words), repeat_count
    
    def _remove_phrase_repetitions(self, text: str) -> Tuple[str, int]:
        """Remove repeated phrases (e.g., 'a joint security partnership. partnership. partnership.')"""
        words = text.split()
        
        if len(words) < 4:
            return text, 0
        
        repeat_count = 0
        
        # Check for 2-4 word phrase repetitions
        for phrase_len in [4, 3, 2]:
            i = 0
            new_words = []
            
            while i < len(words):
                # Get current phrase
                current_phrase = words[i:i + phrase_len]
                
                if len(current_phrase) < phrase_len:
                    new_words.extend(current_phrase)
                    break
                
                new_words.extend(current_phrase)
                i += phrase_len
                
                # Skip any repetitions of this phrase
                current_lower = [w.lower().strip('.,!?:;') for w in current_phrase]
                
                while i + phrase_len <= len(words):
                    next_phrase = words[i:i + phrase_len]
                    next_lower = [w.lower().strip('.,!?:;') for w in next_phrase]
                    
                    if current_lower == next_lower:
                        repeat_count += 1
                        i += phrase_len
                    else:
                        break
            
            words = new_words
        
        return ' '.join(words), repeat_count
    
    def _remove_partial_repetitions(self, text: str) -> str:
        """Remove partial sentence repetitions common in bad transcriptions"""
        sentences = re.split(r'([.!?]+)', text)
        
        if len(sentences) < 2:
            return text
        
        cleaned = []
        seen_starts = set()
        
        for i, part in enumerate(sentences):
            if part in '.!?':
                cleaned.append(part)
                continue
            
            part = part.strip()
            if not part:
                continue
            
            # Get first 5 words as signature
            words = part.split()[:5]
            signature = ' '.join(w.lower() for w in words)
            
            if signature not in seen_starts or len(signature) < 10:
                cleaned.append(part)
                seen_starts.add(signature)
        
        return ' '.join(cleaned)
    
    def _fix_punctuation(self, text: str) -> str:
        """Fix common punctuation issues"""
        # Remove multiple periods
        text = re.sub(r'\.{2,}', '.', text)
        
        # Fix spacing around punctuation
        text = re.sub(r'\s+([.,!?;:])', r'\1', text)
        text = re.sub(r'([.,!?;:])([A-Za-z])', r'\1 \2', text)
        
        # Remove orphaned punctuation
        text = re.sub(r'^\s*[.,!?;:]\s*', '', text)
        
        return text
    
    def extract_key_content(self, text: str) -> Dict[str, Any]:
        """
        Extract the most meaningful content from text for searching
        Returns key phrases, entities, and topic indicators
        """
        # Clean first
        result = self.clean(text)
        cleaned = result['cleaned_text']
        
        # Extract entities (capitalized multi-word phrases)
        entity_pattern = r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b'
        entities = list(set(re.findall(entity_pattern, cleaned)))
        
        # Extract capitalized single words (names, places)
        cap_words = set()
        for word in re.findall(r'\b[A-Z][a-z]+\b', cleaned):
            if len(word) > 2 and word.lower() not in {'the', 'this', 'that', 'with', 'from'}:
                cap_words.add(word)
        
        # Extract numbers and amounts
        numbers = re.findall(r'\b\d+(?:\.\d+)?(?:\s*(?:million|billion|percent|%|years?|decades?))?', cleaned)
        
        # Key topic words (nouns likely to be important)
        topic_words = []
        words = cleaned.split()
        for i, word in enumerate(words):
            clean_word = re.sub(r'[^\w]', '', word)
            if len(clean_word) > 4 and clean_word[0].isupper():
                topic_words.append(clean_word)
        
        return {
            'cleaned_text': cleaned,
            'entities': entities[:10],
            'key_words': list(cap_words)[:15],
            'numbers': numbers[:5],
            'topic_words': topic_words[:10],
            'quality_score': result['quality_score'],
            'is_garbled': result['is_garbled']
        }
