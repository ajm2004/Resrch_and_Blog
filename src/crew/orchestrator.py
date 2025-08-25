"""Hybrid orchestrator for multi-agent content creation using BabyAGI + CrewAI."""

import asyncio
import json
import logging
from datetime import datetime
from typing import List, Dict, Any, Tuple

from config.settings import settings
from config.models import (
    PipelineInput, PipelineResult, ResearchBrief, BlogPost, ContentMetrics, 
    SEOReport, PublishingResult
)
from config.prompts import PromptBuilder
from src.babyagi.researcher import BabyAGIResearcher
from src.agents.crewai_writer import CrewAIWriterAgent
from src.agents.crewai_editor import CrewAIEditorAgent
from src.agents.crewai_publisher import CrewAIPublisherAgent

logger = logging.getLogger(__name__)

class HybridOrchestrator:
    """Orchestrates the hybrid BabyAGI research + CrewAI content creation workflow."""
    
    def __init__(self):
        # BabyAGI for research
        self.researcher = BabyAGIResearcher()
        
        # CrewAI agents for content creation
        self.writer_agent = CrewAIWriterAgent()
        self.editor_agent = CrewAIEditorAgent()
        self.publisher_agent = CrewAIPublisherAgent()
    
    async def run_pipeline(self, pipeline_input: PipelineInput) -> PipelineResult:
        """Run the complete hybrid pipeline from research to publishing."""
        start_time = datetime.now()
        
        try:
            logger.info(f"Starting hybrid pipeline for topic: {pipeline_input.topic}")
            
            # Phase 1: Research using BabyAGI
            logger.info("Phase 1: Research with BabyAGI")
            research_brief = await self.researcher.research_topic(pipeline_input)
            
            # Phase 2: Content creation using CrewAI
            logger.info("Phase 2: Content creation with CrewAI")
            blog_post, content_metrics, seo_report = await self.create_content(
                research_brief, pipeline_input
            )
            
            # Phase 3: Publishing using CrewAI
            logger.info("Phase 3: Publishing with CrewAI")
            publishing_result = await self.publish_content(blog_post.content, pipeline_input)
            
            duration = (datetime.now() - start_time).total_seconds()
            
            result = PipelineResult(
                success=True,
                research_brief=research_brief,
                blog_post=blog_post,
                content_metrics=content_metrics,
                seo_report=seo_report,
                publishing_result=publishing_result,
                pipeline_duration=duration,
                timestamp=datetime.now()
            )
            
            logger.info(f"Hybrid pipeline completed successfully in {duration:.1f}s")
            return result
            
        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()
            logger.error(f"Hybrid pipeline failed after {duration:.1f}s: {e}")
            
            return PipelineResult(
                success=False,
                error_message=str(e),
                pipeline_duration=duration,
                timestamp=datetime.now()
            )
    
    async def create_content(self, research_brief: ResearchBrief, 
                           pipeline_input: PipelineInput) -> Tuple[BlogPost, ContentMetrics, SEOReport]:
        """Orchestrate the content creation workflow."""
        logger.info("Starting CrewAI content creation workflow")
        
        # Step 1: Writer Agent - Create draft
        logger.info("Step 1: Writer Agent - Creating draft")
        draft_content = await self.writer_agent.write_draft(research_brief, pipeline_input)
        
        # Save draft
        draft_path = settings.outputs_path / "draft.md"
        with open(draft_path, 'w', encoding='utf-8') as f:
            f.write(draft_content)
        
        # Step 2: Editor Agent - Edit and optimize
        logger.info("Step 2: Editor Agent - Editing and optimizing")
        edited_content, content_metrics, seo_report = await self.editor_agent.edit_content(
            draft_content, pipeline_input
        )
        
        # Step 3: Create final blog post object
        blog_post = BlogPost(
            title=self._extract_title(edited_content),
            content=edited_content,
            meta_description=seo_report.meta_description,
            tags=pipeline_input.seo_keywords,
            keywords=research_brief.recommended_keywords,
            word_count=content_metrics.word_count,
            estimated_reading_time=self._calculate_reading_time(content_metrics.word_count)
        )
        
        logger.info("CrewAI content creation workflow completed")
        return blog_post, content_metrics, seo_report
    
    async def publish_content(self, content: str, pipeline_input: PipelineInput) -> PublishingResult:
        """Publish content to configured platforms using CrewAI."""
        logger.info("Starting content publishing with CrewAI")
        
        try:
            # Use CrewAI publisher agent
            publishing_result = await self.publisher_agent.publish_content(content, pipeline_input)
            
            logger.info(f"Publishing completed - Success: {publishing_result.success}")
            return publishing_result
            
        except Exception as e:
            logger.error(f"Failed to publish content: {e}")
            
            return PublishingResult(
                success=False,
                platform_results=[],
                local_path="",
                errors=[f"Publishing failed: {str(e)}"],
                summary="Publishing process encountered an error",
                distribution_metrics={"total_platforms": 0, "successful_platforms": 0}
            )
    
    def _extract_title(self, content: str) -> str:
        """Extract title from markdown content."""
        lines = content.split('\n')
        for line in lines:
            if line.startswith('# '):
                return line[2:].strip()
        return "AI Generated Blog Post"
    
    def _calculate_reading_time(self, word_count: int) -> int:
        """Calculate estimated reading time in minutes."""
        # Average reading speed: 200-250 words per minute
        return max(1, word_count // 225)
