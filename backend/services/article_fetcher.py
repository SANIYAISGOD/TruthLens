"""
Article Content Fetcher Service
Fetches and extracts article content for AI comparison
"""

import requests
import re
import logging
from typing import Dict, Any, List, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

logger = logging.getLogger('TruthLens.ArticleFetcher')


class ArticleFetcher:
    """Fetch and extract content from news articles"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
        })
        self.timeout = 8
        self.max_content_length = 5000  # Max characters to extract
    
    def fetch_articles(self, articles: List[Dict[str, Any]], max_articles: int = 8) -> List[Dict[str, Any]]:
        """
        Fetch content for multiple articles in parallel
        
        Args:
            articles: List of article dicts with 'url' field
            max_articles: Maximum articles to fetch
            
        Returns:
            Articles with 'content' field added
        """
        if not articles:
            return []
        
        articles_to_fetch = articles[:max_articles]
        logger.info(f"Fetching content for {len(articles_to_fetch)} articles")
        
        results = []
        
        # Use thread pool for parallel fetching
        with ThreadPoolExecutor(max_workers=4) as executor:
            future_to_article = {
                executor.submit(self._fetch_single, article): article 
                for article in articles_to_fetch
            }
            
            for future in as_completed(future_to_article, timeout=15):
                article = future_to_article[future]
                try:
                    content = future.result()
                    if content:
                        article['content'] = content
                        article['content_fetched'] = True
                    else:
                        article['content'] = article.get('title', '')
                        article['content_fetched'] = False
                except Exception as e:
                    logger.warning(f"Failed to fetch {article.get('url', '')[:50]}: {e}")
                    article['content'] = article.get('title', '')
                    article['content_fetched'] = False
                
                results.append(article)
        
        fetched_count = sum(1 for a in results if a.get('content_fetched'))
        logger.info(f"Successfully fetched content for {fetched_count}/{len(articles_to_fetch)} articles")
        
        return results
    
    def _fetch_single(self, article: Dict[str, Any]) -> Optional[str]:
        """Fetch content from a single article"""
        url = article.get('url', '')
        if not url:
            return None
        
        try:
            response = self.session.get(url, timeout=self.timeout, allow_redirects=True)
            
            if response.status_code != 200:
                return None
            
            html = response.text
            content = self._extract_content(html)
            
            if content and len(content) > 100:
                return content[:self.max_content_length]
            
            return None
            
        except requests.Timeout:
            logger.debug(f"Timeout fetching {url[:50]}")
        except Exception as e:
            logger.debug(f"Error fetching {url[:50]}: {e}")
        
        return None
    
    def _extract_content(self, html: str) -> str:
        """Extract main article content from HTML"""
        if not html:
            return ''
        
        # Remove script and style elements
        html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<header[^>]*>.*?</header>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<footer[^>]*>.*?</footer>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<nav[^>]*>.*?</nav>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<aside[^>]*>.*?</aside>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<!--.*?-->', '', html, flags=re.DOTALL)
        
        # Try to find article content in common containers
        article_content = ''
        
        # Pattern 1: Look for <article> tag
        article_match = re.search(r'<article[^>]*>(.*?)</article>', html, re.DOTALL | re.IGNORECASE)
        if article_match:
            article_content = article_match.group(1)
        
        # Pattern 2: Look for common article content divs
        if not article_content:
            content_patterns = [
                r'<div[^>]*class="[^"]*article[^"]*content[^"]*"[^>]*>(.*?)</div>',
                r'<div[^>]*class="[^"]*story[^"]*body[^"]*"[^>]*>(.*?)</div>',
                r'<div[^>]*class="[^"]*post[^"]*content[^"]*"[^>]*>(.*?)</div>',
                r'<div[^>]*class="[^"]*entry[^"]*content[^"]*"[^>]*>(.*?)</div>',
                r'<main[^>]*>(.*?)</main>',
            ]
            
            for pattern in content_patterns:
                match = re.search(pattern, html, re.DOTALL | re.IGNORECASE)
                if match:
                    article_content = match.group(1)
                    break
        
        # Pattern 3: Extract all paragraphs
        if not article_content:
            article_content = html
        
        # Extract text from paragraphs
        paragraphs = re.findall(r'<p[^>]*>([^<]+(?:<[^/p][^>]*>[^<]*</[^p][^>]*>[^<]*)*)</p>', 
                                article_content, re.DOTALL | re.IGNORECASE)
        
        if paragraphs:
            text_parts = []
            for p in paragraphs:
                # Remove any remaining HTML tags
                clean = re.sub(r'<[^>]+>', '', p)
                clean = clean.strip()
                if len(clean) > 30:  # Only include substantial paragraphs
                    text_parts.append(clean)
            
            return ' '.join(text_parts)
        
        # Fallback: Just strip all HTML and return
        text = re.sub(r'<[^>]+>', ' ', article_content)
        text = re.sub(r'\s+', ' ', text)
        text = text.strip()
        
        return text
    
    def summarize_articles(self, articles: List[Dict[str, Any]]) -> str:
        """
        Create a summary of article contents for AI analysis
        
        Returns a formatted string with article titles and content excerpts
        """
        if not articles:
            return "No articles found."
        
        summary_parts = []
        
        for i, article in enumerate(articles[:10], 1):
            title = article.get('title', 'Unknown Title')
            source = article.get('source', 'Unknown Source')
            content = article.get('content', '')
            reliability = article.get('reliability', 50)
            
            # Get content excerpt
            if content:
                excerpt = content[:500].strip()
                if len(content) > 500:
                    excerpt += '...'
            else:
                excerpt = 'Content not available'
            
            reliability_label = 'reliable' if reliability >= 70 else 'mixed' if reliability >= 50 else 'low'
            
            summary_parts.append(
                f"[Article {i}]\n"
                f"Title: {title}\n"
                f"Source: {source} ({reliability_label} source)\n"
                f"Content: {excerpt}\n"
            )
        
        return '\n'.join(summary_parts)
    
    def get_key_facts(self, articles: List[Dict[str, Any]]) -> List[str]:
        """Extract key facts mentioned across multiple articles"""
        if not articles:
            return []
        
        # Collect all content
        all_content = ' '.join(a.get('content', a.get('title', '')) for a in articles)
        
        if len(all_content) < 100:
            return []
        
        # Extract numbers and statistics
        numbers = re.findall(r'\b\d+(?:\.\d+)?(?:\s*(?:million|billion|percent|%|years?|months?|days?))?\b', all_content)
        
        # Extract quoted text
        quotes = re.findall(r'"([^"]{20,100})"', all_content)
        
        facts = []
        
        # Add unique numbers as potential facts
        seen_nums = set()
        for num in numbers[:5]:
            if num not in seen_nums:
                seen_nums.add(num)
                facts.append(f"Number mentioned: {num}")
        
        # Add quotes
        for quote in quotes[:3]:
            facts.append(f"Quote: \"{quote}\"")
        
        return facts[:8]
