import requests
import json

text = "U.S. Secretary of State Marco Rubio on Wednesday told lawmakers that talks over Greenland would be professional."

# First extract keywords
print("Step 1: Extracting keywords...")
r1 = requests.post('http://127.0.0.1:5000/api/extract-keywords', json={'text': text})
print(f"Keywords Status: {r1.status_code}")
keywords_result = r1.json()
keywords = keywords_result.get('keywords', [])
print(f"Keywords: {keywords}")

# Then search for sources
print("\nStep 2: Searching for sources...")
r2 = requests.post('http://127.0.0.1:5000/api/search-sources', json={'keywords': keywords})
print(f"Sources Status: {r2.status_code}")
sources_result = r2.json()
articles = sources_result.get('articles', [])
print(f"Found {len(articles)} articles")
print("Article titles:")
for i, article in enumerate(articles[:5], 1):
    print(f"  {i}. {article.get('title', 'No title')}")

# Then analyze
print("\nStep 3: Analyzing content...")
r3 = requests.post('http://127.0.0.1:5000/api/analyze', json={
    'originalText': text,
    'keywords': keywords,
    'sources': articles
})
print(f"Analysis Status: {r3.status_code}")
result = r3.json()
print(f"\n=== RESULT ===")
print(f"Verdict: {result.get('verdict')}")
print(f"Confidence: {result.get('confidence')}%")
print(f"Summary: {result.get('summary')}")
print(f"Claims: {len(result.get('claims', []))}")
print(f"Findings: {result.get('findings')}")
print(f"Source Analysis: {result.get('sourceAnalysis')}")
