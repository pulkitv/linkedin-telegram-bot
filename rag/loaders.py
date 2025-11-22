"""Web content loaders and fetchers."""
import requests
from bs4 import BeautifulSoup
from readability import Document
from typing import List, Dict, Optional, Tuple
import time
from urllib.parse import urljoin, urlparse
import hashlib
import os

from app.config import settings
from app.telemetry import get_logger

logger = get_logger(__name__)


class ContentFetcher:
    """Handles web content fetching and processing."""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (compatible; LinkedInResearchBot/1.0)'
        })
        self.cache_dir = os.path.join(settings.storage_path, "content_cache")
        os.makedirs(self.cache_dir, exist_ok=True)
    
    def search_serpapi(self, query: str, num_results: int = 10) -> List[Dict]:
        """Search using SerpAPI."""
        try:
            url = "https://serpapi.com/search"
            params = {
                "engine": "google",
                "q": query,
                "api_key": settings.serpapi_api_key,
                "num": num_results,
                "hl": "en",
                "gl": "us"
            }
            
            response = self.session.get(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            results = []
            
            for result in data.get("organic_results", []):
                results.append({
                    "title": result.get("title", ""),
                    "url": result.get("link", ""),
                    "snippet": result.get("snippet", "")
                })
            
            logger.info("SerpAPI search completed", query=query, results_count=len(results))
            return results
            
        except Exception as e:
            logger.error("SerpAPI search failed", query=query, error=str(e))
            return []
    
    def search_tavily(self, query: str, num_results: int = 10) -> List[Dict]:
        """Search using Tavily API as fallback."""
        if not settings.tavily_api_key:
            return []
        
        try:
            url = "https://api.tavily.com/search"
            headers = {"content-type": "application/json"}
            data = {
                "api_key": settings.tavily_api_key,
                "query": query,
                "search_depth": "advanced",
                "max_results": num_results
            }
            
            response = self.session.post(url, json=data, headers=headers)
            response.raise_for_status()
            
            data = response.json()
            results = []
            
            for result in data.get("results", []):
                results.append({
                    "title": result.get("title", ""),
                    "url": result.get("url", ""),
                    "snippet": result.get("content", "")[:200]
                })
            
            logger.info("Tavily search completed", query=query, results_count=len(results))
            return results
            
        except Exception as e:
            logger.error("Tavily search failed", query=query, error=str(e))
            return []
    
    def fetch_page_content(self, url: str) -> Optional[Tuple[str, str]]:
        """Fetch and clean page content."""
        try:
            # Check cache first
            url_hash = hashlib.md5(url.encode()).hexdigest()
            cache_file = os.path.join(self.cache_dir, f"{url_hash}.txt")
            
            if os.path.exists(cache_file):
                with open(cache_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    title = content.split('\n')[0].replace('TITLE: ', '')
                    text = '\n'.join(content.split('\n')[1:])
                    return title, text
            
            # Fetch from web
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            
            # Fix: Convert response to text if it's bytes
            if isinstance(response.content, bytes):
                html_content = response.content.decode('utf-8', errors='ignore')
            else:
                html_content = response.content
            
            # Extract readable content using string instead of bytes
            doc = Document(html_content)
            title = doc.title()
            content = doc.summary()
            
            # Parse with BeautifulSoup to get clean text
            soup = BeautifulSoup(content, 'html.parser')
            text = soup.get_text()
            
            # Clean up text
            text = '\n'.join(line.strip() for line in text.split('\n') if line.strip())
            
            # Limit text length to prevent overwhelming the AI
            if len(text) > 3000:
                text = text[:3000] + "..."
            
            # Cache the result
            cached_content = f"TITLE: {title}\n{text}"
            with open(cache_file, 'w', encoding='utf-8') as f:
                f.write(cached_content)
            
            logger.info("Page content fetched", url=url, title=title[:50])
            return title, text
            
        except Exception as e:
            logger.error("Failed to fetch page content", url=url, error=str(e))
            return None
    
    def dedupe_domains(self, search_results: List[Dict], max_per_domain: int = 2) -> List[Dict]:
        """Limit results per domain to avoid over-representation."""
        domain_counts = {}
        filtered_results = []
        
        for result in search_results:
            domain = urlparse(result["url"]).netloc.lower()
            domain_count = domain_counts.get(domain, 0)
            
            if domain_count < max_per_domain:
                filtered_results.append(result)
                domain_counts[domain] = domain_count + 1
        
        return filtered_results
    
    def fetch_research_sources(self, query: str, max_sources: int = 8) -> List[Dict]:
        """Fetch sources for a research query."""
        # Try SerpAPI first
        results = self.search_serpapi(query, num_results=max_sources + 2)
        
        # Fallback to Tavily if needed
        if len(results) < max_sources and settings.tavily_api_key:
            tavily_results = self.search_tavily(query, num_results=max_sources)
            results.extend(tavily_results)
        
        # Dedupe by domain
        results = self.dedupe_domains(results, max_per_domain=2)
        
        # Fetch content for each result
        sources = []
        for i, result in enumerate(results[:max_sources]):
            content_result = self.fetch_page_content(result["url"])
            if content_result:
                title, content = content_result
                sources.append({
                    "title": title or result["title"],
                    "url": result["url"],
                    "snippet": result["snippet"],
                    "content": content[:2000]  # Limit content length
                })
            
            # Rate limiting
            if i < len(results) - 1:
                time.sleep(0.5)
        
        logger.info("Research sources fetched", query=query, sources_count=len(sources))
        return sources