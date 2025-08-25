"""Web search tool implementation."""

import asyncio
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import json

try:
    from tavily import TavilyClient
    TAVILY_AVAILABLE = True
except ImportError:
    TAVILY_AVAILABLE = False
    TavilyClient = None

try:
    from serpapi import GoogleSearch
    SERPAPI_AVAILABLE = True
except ImportError:
    SERPAPI_AVAILABLE = False
    GoogleSearch = None

import httpx

from config.settings import settings

logger = logging.getLogger(__name__)

class WebSearchTool:
    """Web search tool with multiple provider support."""
    
    def __init__(self):
        self.tavily_client = None
        self.serpapi_client = None
        self.http_client = httpx.AsyncClient(timeout=30.0)
        
        # Initialize available clients
        if TAVILY_AVAILABLE and settings.TAVILY_API_KEY:
            try:
                self.tavily_client = TavilyClient(api_key=settings.TAVILY_API_KEY)
                logger.info("Tavily search client initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize Tavily client: {e}")
        
        if SERPAPI_AVAILABLE and settings.SERPAPI_API_KEY:
            logger.info("SerpAPI search client initialized")
    
    async def search(self, query: str, max_results: int = 10, 
                    source_types: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """Search for information using available search providers."""
        
        # Try Tavily first (if available)
        if self.tavily_client:
            try:
                return await self._tavily_search(query, max_results, source_types)
            except Exception as e:
                logger.warning(f"Tavily search failed: {e}")
        
        # Fallback to SerpAPI
        if SERPAPI_AVAILABLE and settings.SERPAPI_API_KEY:
            try:
                return await self._serpapi_search(query, max_results)
            except Exception as e:
                logger.warning(f"SerpAPI search failed: {e}")
        
        # Fallback to basic web search (limited functionality)
        logger.warning("No search API available, using basic search")
        return await self._basic_search(query, max_results)
    
    async def _tavily_search(self, query: str, max_results: int, 
                           source_types: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """Search using Tavily API."""
        search_params = {
            "query": query,
            "search_depth": "advanced",
            "max_results": max_results,
            "include_answer": True,
            "include_domains": [],
            "exclude_domains": ["youtube.com", "tiktok.com", "instagram.com"]
        }
        
        # Add domain preferences based on source types
        if source_types:
            if "news" in source_types:
                search_params["include_domains"].extend([
                    "reuters.com", "bbc.com", "cnn.com", "npr.org", "apnews.com"
                ])
            if "academic" in source_types:
                search_params["include_domains"].extend([
                    "arxiv.org", "scholar.google.com", "researchgate.net"
                ])
            if "reports" in source_types:
                search_params["include_domains"].extend([
                    "mckinsey.com", "deloitte.com", "pwc.com", "gartner.com"
                ])
        
        try:
            # Run in thread pool since Tavily is synchronous
            response = await asyncio.get_event_loop().run_in_executor(
                None, lambda: self.tavily_client.search(**search_params)
            )
            
            results = []
            for item in response.get("results", []):
                result = {
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "snippet": item.get("content", ""),
                    "site": self._extract_domain(item.get("url", "")),
                    "score": item.get("score", 0.5),
                    "date": self._parse_date(item.get("published_date")),
                    "source": "tavily"
                }
                results.append(result)
            
            logger.info(f"Tavily search returned {len(results)} results for: {query}")
            return results
            
        except Exception as e:
            logger.error(f"Tavily search error: {e}")
            raise
    
    async def _serpapi_search(self, query: str, max_results: int) -> List[Dict[str, Any]]:
        """Search using SerpAPI."""
        search_params = {
            "q": query,
            "api_key": settings.SERPAPI_API_KEY,
            "engine": "google",
            "num": min(max_results, 20),  # SerpAPI limit
            "safe": "active"
        }
        
        try:
            # Run in thread pool since SerpAPI is synchronous
            search = GoogleSearch(search_params)
            response = await asyncio.get_event_loop().run_in_executor(
                None, search.get_dict
            )
            
            results = []
            for item in response.get("organic_results", []):
                result = {
                    "title": item.get("title", ""),
                    "url": item.get("link", ""),
                    "snippet": item.get("snippet", ""),
                    "site": self._extract_domain(item.get("link", "")),
                    "score": 0.7,  # Default score for SerpAPI results
                    "date": self._parse_date(item.get("date")),
                    "source": "serpapi"
                }
                results.append(result)
            
            logger.info(f"SerpAPI search returned {len(results)} results for: {query}")
            return results
            
        except Exception as e:
            logger.error(f"SerpAPI search error: {e}")
            raise
    
    async def _basic_search(self, query: str, max_results: int) -> List[Dict[str, Any]]:
        """Basic search using DuckDuckGo instant answers (limited)."""
        try:
            # Use DuckDuckGo instant answer API (free, no key required)
            url = "https://api.duckduckgo.com/"
            params = {
                "q": query,
                "format": "json",
                "no_html": "1",
                "skip_disambig": "1"
            }
            
            response = await self.http_client.get(url, params=params)
            data = response.json()
            
            results = []
            
            # Add instant answer if available
            if data.get("Abstract"):
                results.append({
                    "title": data.get("Heading", query),
                    "url": data.get("AbstractURL", ""),
                    "snippet": data.get("Abstract", ""),
                    "site": self._extract_domain(data.get("AbstractURL", "")),
                    "score": 0.8,
                    "date": None,
                    "source": "duckduckgo"
                })
            
            # Add related topics
            for topic in data.get("RelatedTopics", [])[:max_results-1]:
                if isinstance(topic, dict) and topic.get("Text"):
                    results.append({
                        "title": topic.get("Text", "")[:100] + "...",
                        "url": topic.get("FirstURL", ""),
                        "snippet": topic.get("Text", ""),
                        "site": self._extract_domain(topic.get("FirstURL", "")),
                        "score": 0.6,
                        "date": None,
                        "source": "duckduckgo"
                    })
            
            logger.info(f"Basic search returned {len(results)} results for: {query}")
            return results[:max_results]
            
        except Exception as e:
            logger.error(f"Basic search error: {e}")
            # Return empty results rather than failing
            return []
    
    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL."""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            return parsed.netloc.replace("www.", "")
        except:
            return ""
    
    def _parse_date(self, date_str: Optional[str]) -> Optional[datetime]:
        """Parse date string to datetime object."""
        if not date_str:
            return None
        
        try:
            # Try common date formats
            date_formats = [
                "%Y-%m-%d",
                "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%dT%H:%M:%SZ",
                "%B %d, %Y",
                "%b %d, %Y"
            ]
            
            for fmt in date_formats:
                try:
                    return datetime.strptime(date_str, fmt)
                except ValueError:
                    continue
            
            # If no format matches, return None
            return None
            
        except Exception:
            return None
    
    async def validate_url(self, url: str) -> bool:
        """Validate if a URL is accessible."""
        try:
            response = await self.http_client.head(url, follow_redirects=True)
            return response.status_code == 200
        except:
            return False
    
    async def get_search_suggestions(self, query: str) -> List[str]:
        """Get search suggestions for a query."""
        try:
            # Use Google's suggestion API
            url = "http://suggestqueries.google.com/complete/search"
            params = {
                "q": query,
                "client": "firefox",
                "output": "firefox"
            }
            
            response = await self.http_client.get(url, params=params)
            data = response.json()
            
            if isinstance(data, list) and len(data) > 1:
                return data[1][:5]  # Return top 5 suggestions
            
            return []
            
        except Exception as e:
            logger.error(f"Failed to get search suggestions: {e}")
            return []
    
    async def close(self):
        """Close the HTTP client."""
        await self.http_client.aclose()
