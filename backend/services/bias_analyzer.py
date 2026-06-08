"""
Bias Analyzer Service
Analyzes political bias in news content
"""

import re
import json
from typing import Dict, Any, List
from collections import Counter
import requests


class BiasAnalyzer:
    """Analyze political bias in text content"""
    
    # Keyword indicators for political leaning (simplified)
    LEFT_INDICATORS = {
        'progressive': 2, 'social justice': 2, 'climate crisis': 1, 'inequality': 1,
        'systemic racism': 2, 'reproductive rights': 2, 'gun control': 1,
        'universal healthcare': 2, 'living wage': 1, 'marginalized': 1,
        'diversity': 0.5, 'inclusion': 0.5, 'equity': 1, 'working class': 1,
        'corporate greed': 2, 'tax the rich': 2, 'wealth inequality': 1,
        'police reform': 1, 'defund': 2, 'affordable housing': 0.5,
        'immigrants rights': 1, 'undocumented': 0.5
    }
    
    RIGHT_INDICATORS = {
        'traditional values': 2, 'family values': 1, 'pro-life': 2,
        'second amendment': 1, 'border security': 1, 'illegal aliens': 2,
        'tax cuts': 1, 'free market': 1, 'deregulation': 1, 'small government': 1,
        'law and order': 1, 'religious freedom': 1, 'patriot': 0.5,
        'socialist': 1, 'radical left': 2, 'mainstream media': 1,
        'deep state': 2, 'election integrity': 1, 'constitutional': 0.5,
        'fiscal responsibility': 1, 'hard-working americans': 0.5
    }
    
    # Framing patterns
    LEFT_FRAMING = [
        r'climate change|climate crisis|global warming',
        r'black lives matter|blm|racial justice',
        r'healthcare is a right',
        r'income inequality|wealth gap',
        r'lgbtq\+? rights|transgender rights',
        r'women\'s rights|reproductive freedom'
    ]
    
    RIGHT_FRAMING = [
        r'illegal immigrant|illegal alien',
        r'pro-life|unborn child|unborn baby',
        r'government overreach',
        r'liberal media|mainstream media bias',
        r'religious liberty|christian values',
        r'secure the border|border wall'
    ]
    
    def __init__(self, groq_api_key: str = None):
        self.groq_api_key = groq_api_key
        self.groq_url = "https://api.groq.com/openai/v1/chat/completions"
        self.model = "llama-3.1-8b-instant"
    
    def analyze(self, text: str) -> Dict[str, Any]:
        """
        Analyze political bias in text
        
        Returns:
            Dictionary with leaning, score, explanation, and indicators
        """
        # Algorithmic analysis
        algo_result = self._algorithmic_analysis(text)
        
        # AI analysis if available
        if self.groq_api_key:
            try:
                ai_result = self._ai_analysis(text)
                return self._merge_results(algo_result, ai_result)
            except Exception as e:
                print(f"AI bias analysis failed: {e}")
        
        return algo_result
    
    def _algorithmic_analysis(self, text: str) -> Dict[str, Any]:
        """Perform algorithmic bias analysis"""
        text_lower = text.lower()
        
        # Calculate left/right scores
        left_score = 0
        right_score = 0
        left_indicators = []
        right_indicators = []
        
        # Check keyword indicators
        for phrase, weight in self.LEFT_INDICATORS.items():
            if phrase in text_lower:
                left_score += weight
                left_indicators.append(phrase)
        
        for phrase, weight in self.RIGHT_INDICATORS.items():
            if phrase in text_lower:
                right_score += weight
                right_indicators.append(phrase)
        
        # Check framing patterns
        for pattern in self.LEFT_FRAMING:
            if re.search(pattern, text_lower):
                left_score += 1.5
        
        for pattern in self.RIGHT_FRAMING:
            if re.search(pattern, text_lower):
                right_score += 1.5
        
        # Analyze tone and sentiment
        tone_result = self._analyze_tone(text)
        
        # Calculate bias position (-100 = far left, 0 = center, 100 = far right)
        total_score = left_score + right_score
        if total_score == 0:
            bias_position = 0
        else:
            # Normalize to -100 to 100 scale
            bias_position = int(((right_score - left_score) / max(total_score, 1)) * 50)
            bias_position = max(-100, min(100, bias_position))
        
        # Determine leaning
        leaning = self._position_to_leaning(bias_position)
        
        # Generate explanation
        explanation = self._generate_explanation(
            leaning, left_indicators, right_indicators, tone_result
        )
        
        return {
            'leaning': leaning,
            'position': bias_position,  # -100 to 100
            'confidence': self._calculate_confidence(left_score, right_score, total_score),
            'explanation': explanation,
            'indicators': {
                'left': left_indicators[:5],
                'right': right_indicators[:5]
            },
            'tone': tone_result
        }
    
    def _position_to_leaning(self, position: int) -> str:
        """Convert numerical position to leaning label"""
        if position <= -50:
            return 'far-left'
        elif position <= -20:
            return 'left'
        elif position <= -5:
            return 'center-left'
        elif position <= 5:
            return 'center'
        elif position <= 20:
            return 'center-right'
        elif position <= 50:
            return 'right'
        else:
            return 'far-right'
    
    def _calculate_confidence(self, left: float, right: float, total: float) -> int:
        """Calculate confidence in bias assessment"""
        if total < 2:
            return 30  # Low confidence if few indicators
        elif total < 5:
            return 50
        elif total < 10:
            return 70
        else:
            return 85
    
    def _analyze_tone(self, text: str) -> Dict[str, Any]:
        """Analyze the emotional tone of the text"""
        text_lower = text.lower()
        
        # Emotional intensity words
        high_emotion = [
            'outrageous', 'shocking', 'terrifying', 'devastating', 'horrifying',
            'unbelievable', 'disgusting', 'shameful', 'despicable', 'incredible'
        ]
        
        moderate_emotion = [
            'concerning', 'troubling', 'significant', 'important', 'notable',
            'surprising', 'remarkable', 'controversial', 'disputed'
        ]
        
        neutral_words = [
            'reported', 'stated', 'according to', 'announced', 'confirmed',
            'indicated', 'suggested', 'noted', 'explained'
        ]
        
        high_count = sum(1 for word in high_emotion if word in text_lower)
        moderate_count = sum(1 for word in moderate_emotion if word in text_lower)
        neutral_count = sum(1 for word in neutral_words if word in text_lower)
        
        total = high_count + moderate_count + neutral_count
        
        if high_count > moderate_count + neutral_count:
            tone = 'highly_emotional'
            objectivity = 'low'
        elif neutral_count > high_count + moderate_count:
            tone = 'neutral'
            objectivity = 'high'
        elif moderate_count > 0:
            tone = 'moderately_emotional'
            objectivity = 'medium'
        else:
            tone = 'neutral'
            objectivity = 'medium'
        
        return {
            'tone': tone,
            'objectivity': objectivity,
            'emotionalIntensity': min(high_count * 0.3 + moderate_count * 0.1, 1.0)
        }
    
    def _generate_explanation(
        self, 
        leaning: str, 
        left_indicators: List[str], 
        right_indicators: List[str],
        tone: Dict[str, Any]
    ) -> str:
        """Generate human-readable explanation of bias assessment"""
        if leaning == 'center':
            base = "This content appears to be relatively balanced, "
            if tone['objectivity'] == 'high':
                return base + "using neutral language and presenting multiple perspectives."
            else:
                return base + "though some emotional language is present."
        
        direction = 'left' if 'left' in leaning else 'right'
        intensity = 'strongly' if 'far' in leaning else 'somewhat'
        
        explanation = f"This content {intensity} leans {direction}"
        
        indicators = left_indicators if direction == 'left' else right_indicators
        if indicators:
            explanation += f", using language like '{indicators[0]}'"
            if len(indicators) > 1:
                explanation += f" and '{indicators[1]}'"
        
        if tone['emotionalIntensity'] > 0.5:
            explanation += ". The tone is emotionally charged."
        else:
            explanation += "."
        
        return explanation
    
    def _ai_analysis(self, text: str) -> Dict[str, Any]:
        """Use Groq AI for bias analysis"""
        prompt = f"""Analyze the political bias in the following text. Consider:
1. Word choices and framing
2. Sources cited or referenced
3. Topics emphasized or omitted
4. Emotional vs factual language
5. Political implications

Text:
{text[:2000]}

Respond in JSON format:
{{
    "leaning": "far-left/left/center-left/center/center-right/right/far-right",
    "position": -100 to 100 (negative=left, positive=right),
    "confidence": 0-100,
    "explanation": "Brief explanation of bias assessment",
    "leftIndicators": ["phrases showing left bias"],
    "rightIndicators": ["phrases showing right bias"],
    "objectivity": "high/medium/low",
    "suggestsMissingContext": true/false
}}

Be objective and focus on actual bias indicators, not the topic itself."""

        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {self.groq_api_key}'
        }
        data = {
            'model': self.model,
            'messages': [{'role': 'user', 'content': prompt}],
            'temperature': 0.2,
            'max_tokens': 1000
        }

        response = requests.post(
            self.groq_url,
            headers=headers,
            json=data,
            timeout=30
        )

        if response.status_code != 200:
            raise Exception(f"Groq API error: {response.status_code}")

        result = response.json()
        text_response = result['choices'][0]['message']['content']

        # Parse JSON from response
        json_match = re.search(r'\{[\s\S]*\}', text_response)
        if json_match:
            return json.loads(json_match.group())

        return {}
    
    def _merge_results(
        self, 
        algo_result: Dict[str, Any], 
        ai_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Merge algorithmic and AI results"""
        merged = algo_result.copy()
        
        if ai_result:
            # Average positions
            if 'position' in ai_result:
                algo_pos = algo_result.get('position', 0)
                ai_pos = ai_result.get('position', 0)
                merged['position'] = int((algo_pos + ai_pos) / 2)
                merged['leaning'] = self._position_to_leaning(merged['position'])
            
            # Average confidence
            if 'confidence' in ai_result:
                merged['confidence'] = int(
                    (algo_result.get('confidence', 50) + ai_result['confidence']) / 2
                )
            
            # Use AI explanation if available
            if 'explanation' in ai_result:
                merged['explanation'] = ai_result['explanation']
            
            # Merge indicators
            if 'leftIndicators' in ai_result:
                existing = set(merged.get('indicators', {}).get('left', []))
                existing.update(ai_result['leftIndicators'])
                merged['indicators']['left'] = list(existing)[:7]
            
            if 'rightIndicators' in ai_result:
                existing = set(merged.get('indicators', {}).get('right', []))
                existing.update(ai_result['rightIndicators'])
                merged['indicators']['right'] = list(existing)[:7]
            
            # Add AI-specific fields
            if 'objectivity' in ai_result:
                merged['tone']['objectivity'] = ai_result['objectivity']
            if 'suggestsMissingContext' in ai_result:
                merged['suggestsMissingContext'] = ai_result['suggestsMissingContext']
        
        return merged
    
    def get_source_bias(self, source_domain: str) -> Dict[str, Any]:
        """
        Get known bias rating for a news source
        This is a simplified database - in production, use a comprehensive
        media bias database like AllSides or Media Bias/Fact Check
        """
        source_biases = {
            'foxnews.com': {'leaning': 'right', 'reliability': 'mixed'},
            'breitbart.com': {'leaning': 'far-right', 'reliability': 'low'},
            'msnbc.com': {'leaning': 'left', 'reliability': 'mixed'},
            'cnn.com': {'leaning': 'left', 'reliability': 'mixed'},
            'nytimes.com': {'leaning': 'center-left', 'reliability': 'high'},
            'wsj.com': {'leaning': 'center-right', 'reliability': 'high'},
            'washingtonpost.com': {'leaning': 'center-left', 'reliability': 'high'},
            'reuters.com': {'leaning': 'center', 'reliability': 'high'},
            'apnews.com': {'leaning': 'center', 'reliability': 'high'},
            'bbc.com': {'leaning': 'center', 'reliability': 'high'},
            'npr.org': {'leaning': 'center-left', 'reliability': 'high'},
            'theguardian.com': {'leaning': 'left', 'reliability': 'high'},
            'huffpost.com': {'leaning': 'left', 'reliability': 'mixed'},
            'theblaze.com': {'leaning': 'right', 'reliability': 'mixed'},
            'dailywire.com': {'leaning': 'right', 'reliability': 'mixed'},
            'motherjones.com': {'leaning': 'left', 'reliability': 'mixed'},
            'vox.com': {'leaning': 'left', 'reliability': 'mixed'},
            'nationalreview.com': {'leaning': 'right', 'reliability': 'mixed'},
        }
        
        domain_clean = source_domain.lower().replace('www.', '')
        
        if domain_clean in source_biases:
            return source_biases[domain_clean]
        
        return {'leaning': 'unknown', 'reliability': 'unknown'}


# For testing
if __name__ == '__main__':
    analyzer = BiasAnalyzer()
    
    # Test with different texts
    left_text = """
    The progressive movement for climate justice continues to grow as activists
    demand systemic change to address inequality and corporate greed. 
    Advocates for universal healthcare argue that healthcare is a fundamental right,
    not a privilege for the wealthy few.
    """
    
    right_text = """
    Traditional American values are under attack by radical leftists who want
    to defund the police and open our borders. Patriots must stand up for
    religious freedom and fiscal responsibility. The mainstream media refuses
    to report on the crisis at our southern border.
    """
    
    neutral_text = """
    According to government data released Tuesday, the economy grew by 2.1% 
    in the third quarter. Economists noted that while consumer spending increased,
    business investment declined. The Federal Reserve is expected to announce
    its interest rate decision next week.
    """
    
    print("Left-leaning text:")
    print(json.dumps(analyzer.analyze(left_text), indent=2))
    print("\nRight-leaning text:")
    print(json.dumps(analyzer.analyze(right_text), indent=2))
    print("\nNeutral text:")
    print(json.dumps(analyzer.analyze(neutral_text), indent=2))
