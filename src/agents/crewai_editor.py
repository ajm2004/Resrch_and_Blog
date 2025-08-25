"""CrewAI-based Editor Agent implementation."""

import json
import logging
import re
from typing import Dict, Any, Tuple

from crewai import Agent, Task, LLM
from config.settings import settings
from config.models import PipelineInput, ContentMetrics, SEOReport
from src.tools.content_tools import TextAnalyzer, PlagiarismChecker

logger = logging.getLogger(__name__)

class CrewAIEditorAgent:
    """CrewAI-based AI agent responsible for editing and optimizing content."""
    
    def __init__(self):
        # Initialize CrewAI LLM (use fast model for editing)
        self.llm = LLM(
            model=f"gemini/{settings.FAST_MODEL}",
            api_key=settings.GEMINI_API_KEY,
            temperature=0.3,  # Lower temperature for editing
            max_tokens=settings.MAX_OUTPUT_TOKENS
        )
        
        # Create CrewAI Agent
        self.agent = Agent(
            role="Professional Editor and SEO Specialist",
            goal="Refine content for clarity, engagement, and search optimization while maintaining factual accuracy",
            backstory="""You are an experienced editor and SEO specialist with a keen eye for detail. 
            You excel at improving readability, ensuring proper grammar, optimizing content for search engines, 
            and maintaining consistent style. You never alter factual content or remove proper citations.""",
            llm=self.llm,
            verbose=True,
            allow_delegation=False,
            max_iter=2
        )
        
        self.text_analyzer = TextAnalyzer()
        self.plagiarism_checker = PlagiarismChecker()
    
    async def edit_content(self, draft_content: str, pipeline_input: PipelineInput) -> Tuple[str, ContentMetrics, SEOReport]:
        """Edit and optimize the draft content using CrewAI."""
        logger.info("CrewAI Editor starting content optimization")
        
        # Step 1: Analyze initial content
        initial_metrics = self._analyze_content(draft_content)
        
        # Step 2: Create CrewAI editing task
        task = Task(
            description=f"""
            Edit and optimize this blog post draft for {pipeline_input.target_audience} while maintaining all factual content and citations.
            
            DRAFT CONTENT:
            {draft_content}
            
            OPTIMIZATION REQUIREMENTS:
            1. Target readability score: {settings.READABILITY_TARGET}+ (Flesch Reading Ease)
            2. Passive voice usage: <{settings.MAX_PASSIVE_VOICE_PCT}%
            3. Average sentence length: <{settings.AVG_SENTENCE_LENGTH} words
            4. SEO keywords to include naturally: {', '.join(pipeline_input.seo_keywords)}
            5. Ensure keywords appear in title, headers, and first paragraph
            6. Maintain all source citations in [Source N] format
            7. Keep meta description under 155 characters
            
            EDITING GUIDELINES:
            - Improve clarity and flow without changing meaning
            - Fix grammar, spelling, and punctuation errors
            - Enhance subheadings for better scannability
            - Ensure consistent tone: {pipeline_input.tone}
            - Preserve all factual claims and citations
            - Optimize for target word count: {pipeline_input.length_words} words (±10%)
            
            OUTPUT: Return only the edited content in clean Markdown format.
            """,
            expected_output="Optimized blog post in clean Markdown format with improved readability and SEO",
            agent=self.agent
        )
        
        # Execute editing task using CrewAI Crew
        try:
            from crewai import Crew
            
            # Create a crew for task execution
            crew = Crew(
                agents=[self.agent],
                tasks=[task],
                verbose=True
            )
            
            result = crew.kickoff()
            edited_content = str(result)
            
            # Post-process the edited content
            edited_content = self._post_process_edit(edited_content, pipeline_input)
            
            # Step 3: Analyze edited content
            final_metrics = self._analyze_content(edited_content)
            
            # Step 4: Generate SEO report
            seo_report = await self._generate_seo_report(edited_content, pipeline_input)
            
            logger.info("CrewAI Editor optimization completed")
            return edited_content, final_metrics, seo_report
            
        except Exception as e:
            logger.error(f"CrewAI Editor failed: {e}")
            # Fallback to basic cleanup
            cleaned_content = self._basic_cleanup(draft_content, pipeline_input)
            metrics = self._analyze_content(cleaned_content)
            seo_report = await self._generate_seo_report(cleaned_content, pipeline_input)
            return cleaned_content, metrics, seo_report
    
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
        # Extract components
        title = self._extract_title(content)
        meta_desc = self._extract_meta_description(content)
        keyword_placement = self._analyze_keyword_placement(content, pipeline_input.seo_keywords)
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
        content = re.sub(r'^---.*?---\n', '', content, flags=re.DOTALL)
        content = re.sub(r'^#[^#].*?\n', '', content)
        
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
        
        if len(title) > 60:
            recommendations.append("Shorten title to under 60 characters")
        if not keyword_placement["title"]:
            recommendations.append("Include primary keyword in title")
        
        if len(meta_desc) < 120:
            recommendations.append("Expand meta description to 120-155 characters")
        elif len(meta_desc) > 155:
            recommendations.append("Shorten meta description to under 155 characters")
        
        if not keyword_placement["headers"]:
            recommendations.append("Include keywords in subheadings")
        if not keyword_placement["first_paragraph"]:
            recommendations.append("Include primary keyword in first paragraph")
        
        readability = self.text_analyzer.get_readability_score(content)
        if readability < settings.READABILITY_TARGET:
            recommendations.append(f"Improve readability score (current: {readability:.1f})")
        
        return recommendations
    
    def _post_process_edit(self, edited_content: str, pipeline_input: PipelineInput) -> str:
        """Post-process the edited content."""
        # Fix markdown formatting
        edited_content = self._fix_markdown_formatting(edited_content)
        return edited_content
    
    def _fix_markdown_formatting(self, content: str) -> str:
        """Fix common markdown formatting issues."""
        # Ensure proper spacing around headers
        content = re.sub(r'\n(#+\s)', r'\n\n\1', content)
        content = re.sub(r'(#+\s.+)\n([^#\n])', r'\1\n\n\2', content)
        
        # Remove excessive line breaks
        content = re.sub(r'\n{3,}', '\n\n', content)
        
        return content.strip()
    
    def _basic_cleanup(self, content: str, pipeline_input: PipelineInput) -> str:
        """Perform basic cleanup if CrewAI editing fails."""
        content = self._fix_markdown_formatting(content)
        
        if "meta_description:" not in content:
            meta_desc = f"Comprehensive guide to {pipeline_input.topic} for {pipeline_input.target_audience}."
            content = f"---\nmeta_description: {meta_desc}\n---\n\n{content}"
        
        return content
