"""Editor agent implementation."""

import json
import logging
import re
from typing import Dict, Any, Tuple

from config.settings import settings
from config.models import PipelineInput, ContentMetrics, SEOReport
from config.prompts import PromptBuilder
from src.tools.content_tools import TextAnalyzer, PlagiarismChecker

logger = logging.getLogger(__name__)

class EditorAgent:
    """AI agent responsible for editing and optimizing content."""
    
    def __init__(self):
        self._llm_client = None
        self.text_analyzer = TextAnalyzer()
        self.plagiarism_checker = PlagiarismChecker()
    
    @property
    def llm_client(self):
        """Lazy initialization of LLM client."""
        if self._llm_client is None:
            import google.generativeai as genai
            genai.configure(api_key=settings.GEMINI_API_KEY)
            self._llm_client = genai.GenerativeModel(settings.FAST_MODEL)  # Use fast model for editing
        return self._llm_client
    
    async def edit_content(self, draft_content: str, pipeline_input: PipelineInput) -> Tuple[str, ContentMetrics, SEOReport]:
        """Edit and optimize the draft content."""
        logger.info("Starting content editing and optimization")
        
        # Step 1: Analyze initial content
        initial_metrics = self._analyze_content(draft_content)
        
        # Step 2: Perform editing
        edited_content = await self._edit_draft(draft_content, pipeline_input, initial_metrics)
        
        # Step 3: Analyze edited content
        final_metrics = self._analyze_content(edited_content)
        
        # Step 4: Generate SEO report
        seo_report = await self._generate_seo_report(edited_content, pipeline_input)
        
        logger.info("Content editing and optimization completed")
        return edited_content, final_metrics, seo_report
    
    async def _edit_draft(self, draft: str, pipeline_input: PipelineInput, metrics: ContentMetrics) -> str:
        """Edit the draft for clarity, style, and SEO."""
        
        # Build editor prompt
        prompt = PromptBuilder.build_editor_prompt(
            draft_content=draft,
            target_audience=pipeline_input.target_audience,
            readability_target=settings.READABILITY_TARGET,
            max_passive_voice_pct=settings.MAX_PASSIVE_VOICE_PCT,
            avg_sentence_length=settings.AVG_SENTENCE_LENGTH
        )
        
        try:
            response = self.llm_client.generate_content(prompt)
            edited_content = response.text
            
            # Post-process the edited content
            edited_content = self._post_process_edit(edited_content, pipeline_input)
            
            return edited_content
            
        except Exception as e:
            logger.error(f"Failed to edit content: {e}")
            # Return original with basic cleanup
            return self._basic_cleanup(draft, pipeline_input)
    
    def _analyze_content(self, content: str) -> ContentMetrics:
        """Analyze content for various metrics."""
        
        # Extract text content (remove markdown)
        text_content = self._extract_text_from_markdown(content)
        
        metrics = ContentMetrics(
            word_count=self.text_analyzer.get_word_count(text_content),
            readability_score=self.text_analyzer.get_readability_score(text_content),
            passive_voice_percentage=self.text_analyzer.get_passive_voice_percentage(text_content),
            avg_sentence_length=self.text_analyzer.get_avg_sentence_length(text_content),
            keyword_density=self._calculate_keyword_density(text_content),
            citation_count=self._count_citations(content)
        )
        
        return metrics
    
    def _extract_text_from_markdown(self, markdown_content: str) -> str:
        """Extract plain text from markdown."""
        # Remove front matter
        content = re.sub(r'^---.*?---\n', '', markdown_content, flags=re.DOTALL)
        
        # Remove markdown formatting
        content = re.sub(r'#+ ', '', content)  # Headers
        content = re.sub(r'\*\*(.*?)\*\*', r'\1', content)  # Bold
        content = re.sub(r'\*(.*?)\*', r'\1', content)  # Italic
        content = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', content)  # Links
        content = re.sub(r'`([^`]+)`', r'\1', content)  # Code
        
        return content
    
    def _calculate_keyword_density(self, text: str) -> Dict[str, float]:
        """Calculate keyword density."""
        words = text.lower().split()
        total_words = len(words)
        
        if total_words == 0:
            return {}
        
        # Extract potential keywords (3+ chars, not stop words)
        keywords = self.text_analyzer.extract_keywords(text, max_keywords=20)
        
        density = {}
        for keyword in keywords:
            count = text.lower().count(keyword.lower())
            density[keyword] = (count / total_words) * 100
        
        return density
    
    def _count_citations(self, content: str) -> int:
        """Count the number of citations in the content."""
        citation_pattern = r'\[Source \d+\]'
        citations = re.findall(citation_pattern, content)
        return len(citations)
    
    async def _generate_seo_report(self, content: str, pipeline_input: PipelineInput) -> SEOReport:
        """Generate an SEO analysis report."""
        
        # Extract title and meta description
        title = self._extract_title(content)
        meta_desc = self._extract_meta_description(content)
        
        # Analyze keyword placement
        keyword_placement = self._analyze_keyword_placement(content, pipeline_input.seo_keywords)
        
        # Analyze header structure
        headers = self._extract_headers(content)
        
        # Calculate SEO score
        seo_score = self._calculate_seo_score(content, pipeline_input, title, meta_desc, keyword_placement)
        
        # Generate recommendations
        recommendations = self._generate_seo_recommendations(
            content, pipeline_input, title, meta_desc, keyword_placement, seo_score
        )
        
        return SEOReport(
            title_optimization={
                "title": title,
                "length": len(title),
                "keyword_present": any(kw.lower() in title.lower() for kw in pipeline_input.seo_keywords)
            },
            meta_description=meta_desc,
            keyword_placement=keyword_placement,
            header_structure=headers,
            readability_score=self.text_analyzer.get_readability_score(content),
            seo_score=seo_score,
            recommendations=recommendations
        )
    
    def _extract_title(self, content: str) -> str:
        """Extract the main title from content."""
        lines = content.split('\n')
        for line in lines:
            if line.startswith('# '):
                return line[2:].strip()
        return "Untitled"
    
    def _extract_meta_description(self, content: str) -> str:
        """Extract meta description from front matter."""
        match = re.search(r'meta_description:\s*(.+)', content)
        if match:
            return match.group(1).strip('"\'')
        return ""
    
    def _analyze_keyword_placement(self, content: str, keywords: list) -> Dict[str, list]:
        """Analyze where keywords appear in the content."""
        placement = {
            "title": [],
            "headers": [],
            "first_paragraph": [],
            "body": []
        }
        
        # Get content sections
        title = self._extract_title(content)
        headers = self._extract_headers(content)
        first_para = self._extract_first_paragraph(content)
        body = self._extract_text_from_markdown(content)
        
        for keyword in keywords:
            kw_lower = keyword.lower()
            
            if kw_lower in title.lower():
                placement["title"].append(keyword)
            
            if any(kw_lower in header.lower() for header in headers):
                placement["headers"].append(keyword)
            
            if kw_lower in first_para.lower():
                placement["first_paragraph"].append(keyword)
            
            if kw_lower in body.lower():
                placement["body"].append(keyword)
        
        return placement
    
    def _extract_headers(self, content: str) -> list:
        """Extract all headers from markdown content."""
        header_pattern = r'^#+\s+(.+)$'
        headers = re.findall(header_pattern, content, re.MULTILINE)
        return headers
    
    def _extract_first_paragraph(self, content: str) -> str:
        """Extract the first paragraph of content."""
        # Remove front matter and title
        content = re.sub(r'^---.*?---\n', '', content, flags=re.DOTALL)
        content = re.sub(r'^#[^#].*?\n', '', content)
        
        # Get first paragraph
        paragraphs = content.split('\n\n')
        for para in paragraphs:
            para = para.strip()
            if para and not para.startswith('#'):
                return para
        
        return ""
    
    def _calculate_seo_score(self, content: str, pipeline_input: PipelineInput, 
                           title: str, meta_desc: str, keyword_placement: dict) -> float:
        """Calculate overall SEO score."""
        score = 0.0
        
        # Title optimization (20 points)
        if 10 <= len(title) <= 60:
            score += 10
        if keyword_placement["title"]:
            score += 10
        
        # Meta description (15 points)
        if 120 <= len(meta_desc) <= 155:
            score += 10
        if any(kw.lower() in meta_desc.lower() for kw in pipeline_input.seo_keywords):
            score += 5
        
        # Keyword placement (25 points)
        if keyword_placement["headers"]:
            score += 10
        if keyword_placement["first_paragraph"]:
            score += 10
        if len(keyword_placement["body"]) >= len(pipeline_input.seo_keywords) * 0.7:
            score += 5
        
        # Content quality (25 points)
        readability = self.text_analyzer.get_readability_score(content)
        if readability >= settings.READABILITY_TARGET:
            score += 15
        
        word_count = self.text_analyzer.get_word_count(content)
        target_range = (pipeline_input.length_words * 0.9, pipeline_input.length_words * 1.1)
        if target_range[0] <= word_count <= target_range[1]:
            score += 10
        
        # Structure (15 points)
        headers = self._extract_headers(content)
        if len(headers) >= 3:
            score += 10
        if self._count_citations(content) >= 3:
            score += 5
        
        return min(100.0, score)
    
    def _generate_seo_recommendations(self, content: str, pipeline_input: PipelineInput,
                                    title: str, meta_desc: str, keyword_placement: dict, 
                                    seo_score: float) -> list:
        """Generate SEO improvement recommendations."""
        recommendations = []
        
        # Title recommendations
        if len(title) > 60:
            recommendations.append("Shorten title to under 60 characters for better SERP display")
        if not keyword_placement["title"]:
            recommendations.append("Include primary keyword in the title")
        
        # Meta description recommendations
        if len(meta_desc) < 120:
            recommendations.append("Expand meta description to 120-155 characters")
        elif len(meta_desc) > 155:
            recommendations.append("Shorten meta description to under 155 characters")
        
        # Keyword placement recommendations
        if not keyword_placement["headers"]:
            recommendations.append("Include keywords in subheadings (H2/H3)")
        if not keyword_placement["first_paragraph"]:
            recommendations.append("Include primary keyword in the first paragraph")
        
        # Content quality recommendations
        readability = self.text_analyzer.get_readability_score(content)
        if readability < settings.READABILITY_TARGET:
            recommendations.append(f"Improve readability score (current: {readability:.1f}, target: {settings.READABILITY_TARGET}+)")
        
        # Structure recommendations
        headers = self._extract_headers(content)
        if len(headers) < 3:
            recommendations.append("Add more subheadings to improve content structure")
        
        citation_count = self._count_citations(content)
        if citation_count < 3:
            recommendations.append("Add more source citations to improve credibility")
        
        return recommendations
    
    def _post_process_edit(self, edited_content: str, pipeline_input: PipelineInput) -> str:
        """Post-process the edited content."""
        # Ensure proper markdown formatting
        edited_content = self._fix_markdown_formatting(edited_content)
        
        # Ensure target word count is approximately met
        edited_content = self._adjust_length(edited_content, pipeline_input.length_words)
        
        return edited_content
    
    def _fix_markdown_formatting(self, content: str) -> str:
        """Fix common markdown formatting issues."""
        # Ensure proper spacing around headers
        content = re.sub(r'\n(#+\s)', r'\n\n\1', content)
        content = re.sub(r'(#+\s.+)\n([^#\n])', r'\1\n\n\2', content)
        
        # Ensure proper list formatting
        content = re.sub(r'\n(-\s)', r'\n\n\1', content)
        
        # Remove excessive line breaks
        content = re.sub(r'\n{3,}', '\n\n', content)
        
        return content.strip()
    
    def _adjust_length(self, content: str, target_length: int) -> str:
        """Adjust content length to meet target."""
        current_length = self.text_analyzer.get_word_count(content)
        
        # If within 10% of target, leave as is
        if 0.9 * target_length <= current_length <= 1.1 * target_length:
            return content
        
        # For now, just return as is - length adjustment could be implemented
        # with more sophisticated prompting
        return content
    
    def _basic_cleanup(self, content: str, pipeline_input: PipelineInput) -> str:
        """Perform basic cleanup if AI editing fails."""
        # Fix obvious issues
        content = self._fix_markdown_formatting(content)
        
        # Ensure meta description exists
        if "meta_description:" not in content:
            meta_desc = f"Comprehensive guide to {pipeline_input.topic} for {pipeline_input.target_audience}."
            content = f"---\nmeta_description: {meta_desc}\n---\n\n{content}"
        
        return content
