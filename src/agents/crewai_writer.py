"""CrewAI-based Writer Agent implementation."""

import json
import logging
from typing import Dict, Any

from crewai import Agent, Task, LLM
from config.settings import settings
from config.models import PipelineInput, ResearchBrief
from config.prompts import PromptBuilder

logger = logging.getLogger(__name__)

class CrewAIWriterAgent:
    """CrewAI-based AI agent responsible for writing blog post drafts."""
    
    def __init__(self):
        # Initialize CrewAI LLM
        self.llm = LLM(
            model=f"gemini/{settings.DEFAULT_MODEL}",
            api_key=settings.GEMINI_API_KEY,
            temperature=settings.TEMPERATURE,
            max_tokens=settings.MAX_OUTPUT_TOKENS
        )
        
        # Create CrewAI Agent
        self.agent = Agent(
            role="Professional Blog Writer",
            goal="Create engaging, well-structured, evidence-backed blog posts for the target audience",
            backstory="""You are a skilled professional writer specializing in creating compelling blog content. 
            You excel at transforming research into accessible, engaging articles that resonate with specific audiences. 
            Your writing is clear, well-cited, and optimized for both readers and search engines.""",
            llm=self.llm,
            verbose=True,
            allow_delegation=False,
            max_iter=3
        )
    
    async def write_draft(self, research_brief: ResearchBrief, pipeline_input: PipelineInput) -> str:
        """Write a blog post draft based on research brief using CrewAI."""
        logger.info(f"CrewAI Writer creating draft for topic: {research_brief.topic}")
        
        # Prepare research brief for prompt
        research_summary = self._format_research_brief(research_brief)
        
        # Create CrewAI Task
        task = Task(
            description=f"""
            Write a comprehensive {pipeline_input.length_words}-word blog post about "{research_brief.topic}" 
            for {pipeline_input.target_audience} with a {pipeline_input.tone} tone.
            
            RESEARCH BRIEF:
            {research_summary}
            
            REQUIREMENTS:
            1. Follow the suggested outline from the research
            2. Cite all claims using [Source N] format referring to the research sources
            3. Include SEO keywords naturally: {', '.join(pipeline_input.seo_keywords)}
            4. Write compelling subheadings that are scannable
            5. Include a meta description (155 characters max)
            6. Maintain consistent {pipeline_input.tone} voice throughout
            7. End with actionable conclusion
            
            FORMAT: Clean Markdown with proper front matter including meta_description.
            """,
            expected_output="A complete blog post in Markdown format with front matter, proper citations, and SEO optimization",
            agent=self.agent
        )
        
        # Execute task using CrewAI Crew
        try:
            from crewai import Crew
            
            # Create a crew for task execution
            crew = Crew(
                agents=[self.agent],
                tasks=[task],
                verbose=True
            )
            
            result = crew.kickoff()
            
            # Post-process the result
            draft_content = self._post_process_draft(str(result), research_brief)
            
            logger.info("CrewAI Writer draft completed")
            return draft_content
            
        except Exception as e:
            logger.error(f"CrewAI Writer failed: {e}")
            return self._create_fallback_draft(research_brief, pipeline_input)
    
    def _format_research_brief(self, research_brief: ResearchBrief) -> str:
        """Format research brief for the prompt."""
        formatted = f"""
TOPIC: {research_brief.topic}

SUB-QUESTIONS:
{self._format_list(research_brief.sub_questions)}

RESEARCH SOURCES:
{self._format_sources(research_brief.sources)}

KEY INSIGHTS:
{self._format_list(research_brief.insights)}

CONTRADICTIONS/DEBATES:
{self._format_list(research_brief.contradictions)}

SUGGESTED OUTLINE:
{self._format_list(research_brief.outline)}

RECOMMENDED KEYWORDS:
{', '.join(research_brief.recommended_keywords)}
"""
        return formatted.strip()
    
    def _format_list(self, items: list) -> str:
        """Format a list of items."""
        if not items:
            return "None identified"
        return '\n'.join([f"- {item}" for item in items])
    
    def _format_sources(self, sources: list) -> str:
        """Format sources with citations."""
        if not sources:
            return "No sources available"
        
        formatted_sources = []
        for i, source in enumerate(sources, 1):
            source_text = f"[Source {i}] {source.title}\n"
            source_text += f"  URL: {source.url}\n"
            source_text += f"  Site: {source.site}\n"
            if source.date:
                source_text += f"  Date: {source.date}\n"
            source_text += f"  Key Findings:\n"
            for finding in source.key_findings:
                source_text += f"    - {finding}\n"
            formatted_sources.append(source_text)
        
        return '\n'.join(formatted_sources)
    
    def _post_process_draft(self, draft: str, research_brief: ResearchBrief) -> str:
        """Post-process the generated draft."""
        # Ensure proper markdown formatting
        if not draft.startswith('#') and not draft.startswith('---'):
            # Add a title if missing
            title = f"# {research_brief.topic}"
            draft = f"{title}\n\n{draft}"
        
        # Ensure proper citation format
        draft = self._fix_citations(draft, len(research_brief.sources))
        
        # Add meta description if missing
        if "meta_description:" not in draft.lower():
            meta_desc = self._generate_meta_description(draft)
            if not draft.startswith('---'):
                draft = f"---\nmeta_description: {meta_desc}\n---\n\n{draft}"
        
        return draft
    
    def _fix_citations(self, content: str, source_count: int) -> str:
        """Ensure citations are properly formatted."""
        import re
        
        # Find and fix citation patterns
        patterns = [
            r'\(Source (\d+)\)',
            r'\[(\d+)\]',
            r'source (\d+)',
            r'Source (\d+)'
        ]
        
        for pattern in patterns:
            content = re.sub(
                pattern, 
                lambda m: f"[Source {m.group(1)}]" if int(m.group(1)) <= source_count else "[Source 1]",
                content,
                flags=re.IGNORECASE
            )
        
        return content
    
    def _generate_meta_description(self, content: str) -> str:
        """Generate a meta description from content."""
        lines = content.split('\n')
        for line in lines:
            line = line.strip()
            if line and not line.startswith('#') and not line.startswith('---'):
                clean_line = line.replace('[Source', '').replace(']', '')
                if len(clean_line) > 155:
                    return clean_line[:152] + "..."
                return clean_line
        
        return "AI-generated blog post with research-backed insights."
    
    def _create_fallback_draft(self, research_brief: ResearchBrief, pipeline_input: PipelineInput) -> str:
        """Create a basic fallback draft if CrewAI generation fails."""
        return f"""---
meta_description: Comprehensive analysis of {research_brief.topic} for {pipeline_input.target_audience}.
---

# {research_brief.topic}

## Introduction

This post explores {research_brief.topic}, providing insights for {pipeline_input.target_audience}.

## Key Findings

Based on our research, several important trends have emerged:

{self._format_list(research_brief.insights)}

## Analysis

{self._format_list(research_brief.outline)}

## Conclusion

The landscape of {research_brief.topic} continues to evolve, presenting both opportunities and challenges for {pipeline_input.target_audience}.

## Sources

{self._format_sources(research_brief.sources)}
"""
