"""Content extraction and processing tools."""

import asyncio
import logging
import re
from typing import Dict, Any, Optional, List
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
import textstat

try:
    from readability import Document
    READABILITY_AVAILABLE = True
except ImportError:
    READABILITY_AVAILABLE = False
    Document = None

from config.settings import settings

logger = logging.getLogger(__name__)

class ContentExtractor:
    """Extract and process content from web pages."""
    
    def __init__(self):
        self.http_client = httpx.AsyncClient(
            timeout=30.0,
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
        )
    
    async def extract_content(self, url: str) -> Optional[str]:
        """Extract main content from a web page with enhanced error handling."""
        try:
            # Try with different user agents if blocked
            user_agents = [
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            ]
            
            for i, user_agent in enumerate(user_agents):
                try:
                    response = await self.http_client.get(
                        url, 
                        follow_redirects=True,
                        headers={'User-Agent': user_agent},
                        timeout=30.0
                    )
                    response.raise_for_status()
                    html_content = response.text
                    break
                except httpx.HTTPStatusError as e:
                    if e.response.status_code == 403 and i < len(user_agents) - 1:
                        # Try with different user agent
                        continue
                    else:
                        raise e
                except httpx.TimeoutException:
                    if i < len(user_agents) - 1:
                        continue
                    else:
                        raise
            else:
                # All attempts failed
                logger.error(f"All attempts to access {url} failed")
                return None
            
            # Check if we got meaningful content
            if not html_content or len(html_content) < 100:
                logger.warning(f"Got minimal content from {url}")
                return None
            
            # Use readability if available
            if READABILITY_AVAILABLE:
                doc = Document(html_content)
                content = doc.content()
                soup = BeautifulSoup(content, 'html.parser')
            else:
                soup = BeautifulSoup(html_content, 'html.parser')
                # Remove unwanted elements
                for element in soup(['script', 'style', 'nav', 'footer', 'header', 'aside']):
                    element.decompose()
            
            # Extract text content
            text = soup.get_text()
            
            # Check if we got blocked content
            if any(blocked_phrase in text.lower() for blocked_phrase in [
                'access denied', 'blocked', 'forbidden', 'please enable javascript',
                'captcha', 'robot', 'automated traffic', 'please verify'
            ]):
                logger.warning(f"Appears to be blocked content from {url}")
                return None
            
            # Clean up text
            text = self._clean_text(text)
            
            # Final content quality check
            if len(text) < 200:
                logger.warning(f"Extracted content too short from {url}: {len(text)} chars")
                return None
            
            return text
            
        except Exception as e:
            logger.error(f"Failed to extract content from {url}: {e}")
            return None
    
    def _clean_text(self, text: str) -> str:
        """Clean extracted text."""
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove common navigation text
        text = re.sub(r'(Skip to main content|Cookie settings|Privacy policy)', '', text, flags=re.IGNORECASE)
        
        # Remove social media handles
        text = re.sub(r'@\w+', '', text)
        
        # Remove URLs
        text = re.sub(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', '', text)
        
        return text.strip()
    
    async def extract_metadata(self, url: str) -> Dict[str, Any]:
        """Extract metadata from a web page."""
        try:
            response = await self.http_client.get(url, follow_redirects=True)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            metadata = {
                'title': '',
                'description': '',
                'author': '',
                'published_date': '',
                'site_name': '',
                'keywords': []
            }
            
            # Extract title
            title_tag = soup.find('title')
            if title_tag:
                metadata['title'] = title_tag.get_text().strip()
            
            # Extract meta tags
            meta_tags = soup.find_all('meta')
            for tag in meta_tags:
                name = tag.get('name', '').lower()
                property = tag.get('property', '').lower()
                content = tag.get('content', '')
                
                if name == 'description' or property == 'og:description':
                    metadata['description'] = content
                elif name == 'author':
                    metadata['author'] = content
                elif name == 'keywords':
                    metadata['keywords'] = [k.strip() for k in content.split(',')]
                elif property == 'og:site_name':
                    metadata['site_name'] = content
                elif name == 'article:published_time' or property == 'article:published_time':
                    metadata['published_date'] = content
            
            return metadata
            
        except Exception as e:
            logger.error(f"Failed to extract metadata from {url}: {e}")
            return {}
    
    async def close(self):
        """Close the HTTP client."""
        await self.http_client.aclose()

class TextAnalyzer:
    """Analyze text content for various metrics."""
    
    @staticmethod
    def get_readability_score(text: str) -> float:
        """Get Flesch reading ease score."""
        try:
            return textstat.flesch_reading_ease(text)
        except:
            return 0.0
    
    @staticmethod
    def get_word_count(text: str) -> int:
        """Get word count."""
        return len(text.split())
    
    @staticmethod
    def get_sentence_count(text: str) -> int:
        """Get sentence count."""
        return textstat.sentence_count(text)
    
    @staticmethod
    def get_avg_sentence_length(text: str) -> float:
        """Get average sentence length."""
        word_count = TextAnalyzer.get_word_count(text)
        sentence_count = TextAnalyzer.get_sentence_count(text)
        
        if sentence_count > 0:
            return word_count / sentence_count
        return 0.0
    
    @staticmethod
    def get_passive_voice_percentage(text: str) -> float:
        """Estimate passive voice percentage."""
        # Simple heuristic: count "was/were + past participle" patterns
        sentences = re.split(r'[.!?]+', text)
        passive_count = 0
        
        for sentence in sentences:
            # Look for passive voice indicators
            if re.search(r'\b(was|were|is|are|am|being|been)\s+\w+ed\b', sentence, re.IGNORECASE):
                passive_count += 1
        
        if len(sentences) > 0:
            return (passive_count / len(sentences)) * 100
        return 0.0
    
    @staticmethod
    def extract_keywords(text: str, max_keywords: int = 10) -> List[str]:
        """Extract keywords from text using simple frequency analysis."""
        # Remove common stop words
        stop_words = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with',
            'by', 'from', 'up', 'about', 'into', 'through', 'during', 'before', 'after',
            'above', 'below', 'between', 'among', 'this', 'that', 'these', 'those',
            'i', 'me', 'my', 'myself', 'we', 'our', 'ours', 'ourselves', 'you', 'your',
            'yours', 'yourself', 'yourselves', 'he', 'him', 'his', 'himself', 'she', 'her',
            'hers', 'herself', 'it', 'its', 'itself', 'they', 'them', 'their', 'theirs',
            'themselves', 'what', 'which', 'who', 'whom', 'this', 'that', 'these', 'those',
            'am', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had',
            'having', 'do', 'does', 'did', 'doing', 'will', 'would', 'should', 'could',
            'can', 'may', 'might', 'must', 'shall'
        }
        
        # Extract words
        words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
        
        # Count frequency
        word_freq = {}
        for word in words:
            if word not in stop_words:
                word_freq[word] = word_freq.get(word, 0) + 1
        
        # Sort by frequency
        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        
        return [word for word, freq in sorted_words[:max_keywords]]

class PlagiarismChecker:
    """Simple plagiarism detection using text similarity."""
    
    @staticmethod
    def calculate_similarity(text1: str, text2: str) -> float:
        """Calculate similarity between two texts using Jaccard similarity."""
        # Tokenize texts
        words1 = set(re.findall(r'\b\w+\b', text1.lower()))
        words2 = set(re.findall(r'\b\w+\b', text2.lower()))
        
        # Calculate Jaccard similarity
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        if len(union) == 0:
            return 0.0
        
        return len(intersection) / len(union)
    
    @staticmethod
    def check_n_gram_overlap(text1: str, text2: str, n: int = 3) -> float:
        """Check n-gram overlap between texts."""
        def get_n_grams(text: str, n: int) -> set:
            words = text.lower().split()
            return set([' '.join(words[i:i+n]) for i in range(len(words)-n+1)])
        
        ngrams1 = get_n_grams(text1, n)
        ngrams2 = get_n_grams(text2, n)
        
        if len(ngrams1) == 0 or len(ngrams2) == 0:
            return 0.0
        
        intersection = ngrams1.intersection(ngrams2)
        return len(intersection) / min(len(ngrams1), len(ngrams2))
    
    @staticmethod
    def check_against_sources(content: str, sources: List[str]) -> Dict[str, float]:
        """Check content against multiple source texts."""
        similarities = {}
        
        for i, source in enumerate(sources):
            similarity = PlagiarismChecker.calculate_similarity(content, source)
            similarities[f"source_{i}"] = similarity
        
        return similarities
