"""SEO optimization tools."""

import re
from typing import Dict, List, Any
from urllib.parse import urlparse

class SEOAnalyzer:
    """Tools for SEO analysis and optimization."""
    
    @staticmethod
    def analyze_title(title: str, keywords: List[str]) -> Dict[str, Any]:
        """Analyze title for SEO optimization."""
        analysis = {
            "length": len(title),
            "character_count": len(title),
            "word_count": len(title.split()),
            "keyword_present": False,
            "keywords_found": [],
            "recommendations": []
        }
        
        # Check for keywords
        title_lower = title.lower()
        for keyword in keywords:
            if keyword.lower() in title_lower:
                analysis["keyword_present"] = True
                analysis["keywords_found"].append(keyword)
        
        # Length recommendations
        if len(title) < 30:
            analysis["recommendations"].append("Title is too short, consider expanding to 30-60 characters")
        elif len(title) > 60:
            analysis["recommendations"].append("Title is too long, consider shortening to under 60 characters")
        
        # Keyword recommendations
        if not analysis["keyword_present"]:
            analysis["recommendations"].append("Include target keywords in the title")
        
        return analysis
    
    @staticmethod
    def analyze_meta_description(description: str, keywords: List[str]) -> Dict[str, Any]:
        """Analyze meta description for SEO."""
        analysis = {
            "length": len(description),
            "keyword_present": False,
            "keywords_found": [],
            "recommendations": []
        }
        
        # Check for keywords
        desc_lower = description.lower()
        for keyword in keywords:
            if keyword.lower() in desc_lower:
                analysis["keyword_present"] = True
                analysis["keywords_found"].append(keyword)
        
        # Length recommendations
        if len(description) < 120:
            analysis["recommendations"].append("Meta description is too short, expand to 120-155 characters")
        elif len(description) > 155:
            analysis["recommendations"].append("Meta description is too long, shorten to under 155 characters")
        
        # Keyword recommendations
        if not analysis["keyword_present"]:
            analysis["recommendations"].append("Include target keywords in meta description")
        
        return analysis
    
    @staticmethod
    def analyze_content_structure(content: str) -> Dict[str, Any]:
        """Analyze content structure for SEO."""
        # Extract headers
        h1_pattern = r'^# (.+)$'
        h2_pattern = r'^## (.+)$'
        h3_pattern = r'^### (.+)$'
        
        h1_headers = re.findall(h1_pattern, content, re.MULTILINE)
        h2_headers = re.findall(h2_pattern, content, re.MULTILINE)
        h3_headers = re.findall(h3_pattern, content, re.MULTILINE)
        
        # Count paragraphs
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip() and not p.startswith('#')]
        
        analysis = {
            "h1_count": len(h1_headers),
            "h2_count": len(h2_headers),
            "h3_count": len(h3_headers),
            "paragraph_count": len(paragraphs),
            "recommendations": []
        }
        
        # Structure recommendations
        if analysis["h1_count"] == 0:
            analysis["recommendations"].append("Add an H1 header (main title)")
        elif analysis["h1_count"] > 1:
            analysis["recommendations"].append("Use only one H1 header per page")
        
        if analysis["h2_count"] < 2:
            analysis["recommendations"].append("Add more H2 subheadings to improve structure")
        
        if analysis["paragraph_count"] < 3:
            analysis["recommendations"].append("Add more content paragraphs")
        
        return analysis
    
    @staticmethod
    def calculate_keyword_density(content: str, keywords: List[str]) -> Dict[str, float]:
        """Calculate keyword density for each keyword."""
        # Remove markdown formatting for accurate word count
        text = re.sub(r'[#*`\[\]()]', '', content)
        words = text.lower().split()
        total_words = len(words)
        
        if total_words == 0:
            return {}
        
        density = {}
        for keyword in keywords:
            keyword_lower = keyword.lower()
            count = content.lower().count(keyword_lower)
            density[keyword] = (count / total_words) * 100
        
        return density
    
    @staticmethod
    def generate_seo_suggestions(content: str, keywords: List[str], 
                               target_audience: str) -> List[str]:
        """Generate specific SEO improvement suggestions."""
        suggestions = []
        
        # Analyze current state
        title_analysis = SEOAnalyzer.analyze_title(
            SEOAnalyzer._extract_title(content), keywords
        )
        structure_analysis = SEOAnalyzer.analyze_content_structure(content)
        keyword_density = SEOAnalyzer.calculate_keyword_density(content, keywords)
        
        # Add suggestions based on analysis
        suggestions.extend(title_analysis["recommendations"])
        suggestions.extend(structure_analysis["recommendations"])
        
        # Keyword density suggestions
        for keyword, density in keyword_density.items():
            if density < 0.5:
                suggestions.append(f"Increase usage of '{keyword}' (current density: {density:.1f}%)")
            elif density > 3.0:
                suggestions.append(f"Reduce usage of '{keyword}' to avoid keyword stuffing (current density: {density:.1f}%)")
        
        # Audience-specific suggestions
        if "technical" in target_audience.lower():
            suggestions.append("Consider adding technical details and specifications")
        elif "business" in target_audience.lower():
            suggestions.append("Include business impact and ROI information")
        elif "general" in target_audience.lower():
            suggestions.append("Ensure content is accessible to general readers")
        
        return suggestions
    
    @staticmethod
    def _extract_title(content: str) -> str:
        """Extract title from markdown content."""
        lines = content.split('\n')
        for line in lines:
            if line.startswith('# '):
                return line[2:].strip()
        return ""

class LinkAnalyzer:
    """Tools for analyzing and optimizing links."""
    
    @staticmethod
    def extract_links(content: str) -> Dict[str, List[str]]:
        """Extract internal and external links from content."""
        # Find all markdown links
        link_pattern = r'\[([^\]]+)\]\(([^\)]+)\)'
        links = re.findall(link_pattern, content)
        
        internal_links = []
        external_links = []
        
        for text, url in links:
            parsed = urlparse(url)
            if parsed.netloc:
                external_links.append({"text": text, "url": url, "domain": parsed.netloc})
            else:
                internal_links.append({"text": text, "url": url})
        
        return {
            "internal": internal_links,
            "external": external_links,
            "total_count": len(links)
        }
    
    @staticmethod
    def analyze_link_quality(links: List[Dict[str, str]]) -> Dict[str, Any]:
        """Analyze the quality of external links."""
        if not links:
            return {"quality_score": 0, "recommendations": ["Add relevant external links"]}
        
        high_authority_domains = [
            'wikipedia.org', 'github.com', 'stackoverflow.com', 'medium.com',
            'harvard.edu', 'mit.edu', 'stanford.edu', 'ieee.org', 'acm.org',
            'nature.com', 'science.org', 'reuters.com', 'bbc.com', 'nytimes.com'
        ]
        
        quality_score = 0
        recommendations = []
        
        for link in links:
            domain = link.get('domain', '').lower()
            if any(auth_domain in domain for auth_domain in high_authority_domains):
                quality_score += 10
        
        # Normalize score
        quality_score = min(100, (quality_score / len(links)) * 10)
        
        if quality_score < 50:
            recommendations.append("Include more links to authoritative sources")
        
        if len(links) < 3:
            recommendations.append("Add more external links to credible sources")
        
        return {
            "quality_score": quality_score,
            "recommendations": recommendations
        }
