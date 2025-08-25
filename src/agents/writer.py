"""Writer agent implementation."""

import json
import logging
from typing import Dict, Any

from config.settings import settings
from config.models import PipelineInput, ResearchBrief
from config.prompts import PromptBuilder

logger = logging.getLogger(__name__)

class WriterAgent:
    """AI agent responsible for writing blog post drafts."""
    
    def __init__(self):
        self._llm_client = None
    
    @property
    def llm_client(self):
        """Lazy initialization of LLM client."""
        if self._llm_client is None:
            import google.generativeai as genai
            genai.configure(api_key=settings.GEMINI_API_KEY)
            self._llm_client = genai.GenerativeModel(settings.DEFAULT_MODEL)
        return self._llm_client
    
    async def write_draft(self, research_brief: ResearchBrief, pipeline_input: PipelineInput) -> str:
        """Write a blog post draft based on research brief."""
        logger.info(f"Writing draft for topic: {research_brief.topic}")
        
        # Prepare research brief for prompt
        research_summary = self._format_research_brief(research_brief)
        
        # Build writer prompt
        prompt = PromptBuilder.build_writer_prompt(
            research_brief=research_summary,
            target_audience=pipeline_input.target_audience,
            length_words=pipeline_input.length_words,
            tone=pipeline_input.tone,
            seo_keywords=pipeline_input.seo_keywords
        )
        
        # Generate content
        try:
            response = self.llm_client.generate_content(prompt)
            draft_content = response.text
            
            # Post-process the draft
            draft_content = self._post_process_draft(draft_content, research_brief)
            
            logger.info("Draft writing completed")
            return draft_content
            
        except Exception as e:
            logger.error(f"Failed to write draft: {e}")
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

DATA GAPS:
{self._format_list(research_brief.data_gaps)}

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
        if not draft.startswith('#'):
            # Add a title if missing
            title = f"# {research_brief.topic}"
            draft = f"{title}\n\n{draft}"
        
        # Ensure proper citation format
        draft = self._fix_citations(draft, len(research_brief.sources))
        
        # Add meta description if missing
        if "meta_description:" not in draft.lower():
            meta_desc = self._generate_meta_description(draft)
            draft = f"---\nmeta_description: {meta_desc}\n---\n\n{draft}"
        
        return draft
    
    def _fix_citations(self, content: str, source_count: int) -> str:
        """Ensure citations are properly formatted."""
        import re
        
        # Find and fix citation patterns
        # Look for patterns like (Source 1), [1], etc. and standardize to [Source N]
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
        # Extract first paragraph or first 150 characters
        lines = content.split('\n')
        for line in lines:
            line = line.strip()
            if line and not line.startswith('#') and not line.startswith('---'):
                # Clean up and truncate
                clean_line = line.replace('[Source', '').replace(']', '')
                if len(clean_line) > 155:
                    return clean_line[:152] + "..."
                return clean_line
        
        return "AI-generated blog post with research-backed insights."
    
    def _create_fallback_draft(self, research_brief: ResearchBrief, pipeline_input: PipelineInput) -> str:
        """Create a basic fallback draft if AI generation fails."""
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
