"""
GDELT API Service - Enhanced Version
Search for related news articles using GDELT with RSS fallback
"""

import requests
import xml.etree.ElementTree as ET
from typing import List, Dict, Any
from datetime import datetime
from urllib.parse import quote, urlencode, urlparse, unquote
import re
import logging
import time

logger = logging.getLogger('TruthLens.GDELT')


class GDELTService:
    """GDELT search with RSS fallback for reliability"""

    API_V2_DOC = "https://api.gdeltproject.org/api/v2/doc/doc"

    # RSS feeds from reliable sources (no API key needed)
    RSS_FEEDS = [
        "https://feeds.bbci.co.uk/news/rss.xml",
        "https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml",
        "https://feeds.reuters.com/reuters/topNews",
        "https://rss.cnn.com/rss/edition.rss",
        "https://feeds.npr.org/1001/rss.xml",
        "https://www.theguardian.com/world/rss",
        "https://feeds.washingtonpost.com/rss/world",
        "https://www.aljazeera.com/xml/rss/all.xml",
        "https://timesofindia.indiatimes.com/rssfeedstopstories.cms",
        "https://www.thehindu.com/news/feeder/default.rss",
    ]

    RELIABLE_SOURCES = {
        'reuters.com': 95, 'apnews.com': 95, 'afp.com': 92,
        'bbc.com': 90, 'bbc.co.uk': 90, 'npr.org': 85,
        'nytimes.com': 85, 'wsj.com': 85, 'washingtonpost.com': 82,
        'economist.com': 88, 'theguardian.com': 80, 'bloomberg.com': 85,
        'ft.com': 85, 'aljazeera.com': 78,
        'politico.com': 82, 'thehill.com': 80, 'axios.com': 82,
        'usatoday.com': 78, 'time.com': 80, 'forbes.com': 78,
        'nbcnews.com': 70, 'cbsnews.com': 72, 'abcnews.go.com': 72,
        'cnn.com': 65, 'foxnews.com': 55, 'newsweek.com': 70,
        'snopes.com': 92, 'politifact.com': 92, 'factcheck.org': 92,
        'euronews.com': 78, 'dw.com': 80, 'france24.com': 78,
        'ndtv.com': 75, 'indiatoday.in': 75, 'hindustantimes.com': 75,
        'thehindu.com': 80, 'indianexpress.com': 78,
        'timesofindia.indiatimes.com': 72, 'economictimes.indiatimes.com': 78,
        'livemint.com': 78, 'news18.com': 70, 'firstpost.com': 70,
        'scmp.com': 78, 'straitstimes.com': 78, 'abc.net.au': 80,
        'cbc.ca': 80, 'globalnews.ca': 75,
    }

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (compatible; TruthLens/2.0; fact-checking)',
            'Accept': 'application/json, application/rss+xml, text/xml, */*'
        })

    def search(self, queries: List[str], max_results: int = 15) -> List[Dict[str, Any]]:
        """Search for articles using GDELT first, RSS feeds as fallback"""
        if not queries:
            return []

        logger.info(f"Searching with {len(queries)} queries: {queries}")

        all_articles = []
        seen_urls = set()

        # --- Strategy 1: GDELT V2 (short timeout, short timespan) ---
        for query in queries[:3]:
            if not query or len(query.strip()) < 3:
                continue
            articles = self._search_gdelt(query, max_results=10)
            for a in articles:
                url = a.get('url', '')
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    all_articles.append(a)
            if len(all_articles) >= max_results:
                break
            time.sleep(0.3)

        logger.info(f"GDELT returned {len(all_articles)} articles")

        # --- Strategy 2: RSS fallback if GDELT gave nothing ---
        if len(all_articles) < 3:
            logger.info("GDELT insufficient, falling back to RSS feeds...")
            rss_articles = self._search_rss(queries)
            for a in rss_articles:
                url = a.get('url', '')
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    all_articles.append(a)
            logger.info(f"RSS added {len(rss_articles)} articles, total: {len(all_articles)}")

        # Rank and return
        all_articles = self._rank_by_relevance(all_articles, queries)
        all_articles.sort(key=lambda x: x.get('relevance_score', 0), reverse=True)
        return all_articles[:max_results]

    def _search_gdelt(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """Query GDELT V2 with aggressive timeout"""
        try:
            clean_query = self._clean_query(query)
            if not clean_query:
                return []

            params = {
                'query': clean_query,
                'mode': 'artlist',
                'format': 'json',
                'maxrecords': max_results * 2,
                'timespan': '2weeks',   # shorter = faster response
                'sort': 'DateDesc'
            }

            url = f"{self.API_V2_DOC}?{urlencode(params)}"
            logger.info(f"GDELT query: {url}")

            response = self.session.get(url, timeout=8)  # short timeout

            if response.status_code != 200:
                logger.warning(f"GDELT status {response.status_code}")
                return []

            try:
                data = response.json()
            except ValueError:
                logger.warning("GDELT returned non-JSON")
                return []

            articles_raw = data.get('articles', [])
            if not articles_raw:
                # Try longer timespan once
                params['timespan'] = '1month'
                url2 = f"{self.API_V2_DOC}?{urlencode(params)}"
                r2 = self.session.get(url2, timeout=8)
                if r2.status_code == 200:
                    try:
                        articles_raw = r2.json().get('articles', [])
                    except ValueError:
                        pass

            articles = []
            for a in articles_raw[:max_results]:
                title = a.get('title', '').strip()
                url_a = a.get('url', '')
                if not title or not url_a or 'gdeltproject.org' in url_a:
                    continue
                domain = self._extract_domain(url_a)
                articles.append({
                    'title': title,
                    'url': url_a,
                    'source': domain,
                    'date': self._parse_date(a.get('seendate', '')),
                    'reliability': self._get_reliability(domain),
                    'relevance_score': 0,
                })

            return articles

        except requests.Timeout:
            logger.warning("GDELT timed out")
        except Exception as e:
            logger.error(f"GDELT error: {e}")

        return []

    def _search_rss(self, queries: List[str]) -> List[Dict[str, Any]]:
        """Fetch RSS feeds and filter articles matching the queries"""
        # Build keyword set from queries
        keywords = set()
        for q in queries:
            for word in q.lower().split():
                if len(word) > 3:
                    keywords.add(word)

        all_articles = []
        seen_urls = set()

        for feed_url in self.RSS_FEEDS:
            try:
                resp = self.session.get(feed_url, timeout=6)
                if resp.status_code != 200:
                    continue

                root = ET.fromstring(resp.content)
                # Handle both RSS and Atom
                ns = {'atom': 'http://www.w3.org/2005/Atom'}
                items = root.findall('.//item') or root.findall('.//atom:entry', ns)

                for item in items[:30]:
                    title_el = item.find('title')
                    link_el = item.find('link')
                    desc_el = item.find('description') or item.find('summary')

                    title = title_el.text.strip() if title_el is not None and title_el.text else ''
                    # Atom feeds put URL in link text or href attribute
                    if link_el is not None:
                        url = link_el.text or link_el.get('href', '')
                    else:
                        url = ''

                    if not title or not url or url in seen_urls:
                        continue

                    # Check if article matches any keyword
                    combined = (title + ' ' + (desc_el.text or '' if desc_el is not None else '')).lower()
                    match_count = sum(1 for kw in keywords if kw in combined)

                    if match_count >= 1:
                        domain = self._extract_domain(url)
                        all_articles.append({
                            'title': title,
                            'url': url.strip(),
                            'source': domain,
                            'date': datetime.now().isoformat(),
                            'reliability': self._get_reliability(domain),
                            'relevance_score': match_count,
                        })
                        seen_urls.add(url)

            except ET.ParseError:
                logger.warning(f"RSS parse error for {feed_url}")
            except requests.Timeout:
                logger.warning(f"RSS timeout for {feed_url}")
            except Exception as e:
                logger.warning(f"RSS error for {feed_url}: {e}")

        return all_articles

    def _rank_by_relevance(self, articles: List[Dict], queries: List[str]) -> List[Dict]:
        """Score articles by keyword overlap with queries"""
        query_words = set()
        for q in queries:
            for word in q.lower().split():
                if len(word) > 2:
                    query_words.add(word)

        for article in articles:
            title_words = set(article.get('title', '').lower().split())
            overlap = len(query_words & title_words)
            reliability_bonus = (article.get('reliability', 50) - 50) / 100
            article['relevance_score'] = overlap * 2 + reliability_bonus

        return articles

    def _clean_query(self, query: str) -> str:
        query = re.sub(r'[^\w\s\'".-]', ' ', query)
        return ' '.join(query.split()).strip()

    def _extract_domain(self, url: str) -> str:
        try:
            return urlparse(url).netloc.replace('www.', '')
        except:
            return 'unknown'

    def _parse_date(self, date_str: str) -> str:
        if not date_str:
            return datetime.now().isoformat()
        try:
            if len(date_str) >= 8 and date_str[:8].isdigit():
                return datetime.strptime(date_str[:8], '%Y%m%d').isoformat()
        except:
            pass
        return date_str

    def _get_reliability(self, domain: str) -> int:
        domain_clean = domain.lower().replace('www.', '')
        if domain_clean in self.RELIABLE_SOURCES:
            return self.RELIABLE_SOURCES[domain_clean]
        for known, score in self.RELIABLE_SOURCES.items():
            if known in domain_clean:
                return score
        return 50

    def get_source_info(self, domain: str) -> Dict[str, Any]:
        reliability = self._get_reliability(domain)
        if reliability >= 85:
            tier = 'highly reliable'
        elif reliability >= 70:
            tier = 'reliable'
        elif reliability >= 55:
            tier = 'mixed reliability'
        else:
            tier = 'low reliability'
        return {'domain': domain, 'reliability_score': reliability, 'tier': tier}

    def search_fact_checks(self, claim: str) -> List[Dict[str, Any]]:
        return self._search_gdelt(
            f'{claim} site:snopes.com OR site:politifact.com OR site:factcheck.org',
            max_results=5
        )
