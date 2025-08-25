"""CrewAI-based Publisher Agent implementation."""

import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from pathlib import Path

from crewai import Agent, Task, LLM
from config.settings import settings
from config.models import PipelineInput, PublishingResult, PlatformSettings
from src.tools.publishing import LocalPublisher

logger = logging.getLogger(__name__)

class CrewAIPublisherAgent:
    """CrewAI-based AI agent responsible for publishing and distributing content."""
    
    def __init__(self):
        # Initialize CrewAI LLM
        self.llm = LLM(
            model=f"gemini/{settings.FAST_MODEL}",
            api_key=settings.GEMINI_API_KEY,
            temperature=0.1,  # Very low temperature for publishing consistency
            max_tokens=2000
        )
        
        # Create CrewAI Agent
        self.agent = Agent(
            role="Content Publishing and Distribution Specialist",
            goal="Publish and distribute content across multiple platforms with optimized formatting and metadata",
            backstory="""You are a publishing specialist who understands the nuances of different content platforms. 
            You excel at adapting content formatting, writing compelling titles and descriptions for each platform, 
            and ensuring maximum reach and engagement while maintaining consistency across channels.""",
            llm=self.llm,
            verbose=True,
            allow_delegation=False,
            max_iter=1
        )
        
        # Initialize publisher
        self.local_publisher = LocalPublisher()
    
    async def publish_content(self, content: str, pipeline_input: PipelineInput) -> PublishingResult:
        """Publish content to specified platforms using CrewAI optimization."""
        logger.info("CrewAI Publisher starting content distribution")
        
        results = []
        errors = []
        
        # Step 1: Analyze and optimize content for each platform
        optimized_content = await self._optimize_for_platforms(content, pipeline_input)
        
        # Step 2: Save local copy
        local_path = await self._save_local_copy(content, pipeline_input)
        
        # Step 3: Publish to each platform
        for platform in pipeline_input.platforms:
            try:
                result = await self._publish_to_platform(
                    platform, optimized_content[platform], pipeline_input
                )
                results.append(result)
                logger.info(f"Successfully published to {platform}")
                
            except Exception as e:
                error_msg = f"Failed to publish to {platform}: {str(e)}"
                errors.append(error_msg)
                logger.error(error_msg)
        
        # Step 4: Generate distribution summary
        summary = await self._generate_distribution_summary(results, errors, pipeline_input)
        
        return PublishingResult(
            success=len(errors) == 0,
            platform_results=results,
            local_path=local_path,
            errors=errors,
            summary=summary,
            distribution_metrics=self._calculate_distribution_metrics(results)
        )
    
    async def _optimize_for_platforms(self, content: str, pipeline_input: PipelineInput) -> Dict[str, str]:
        """Optimize content for each target platform using CrewAI."""
        optimized_content = {}
        
        for platform in pipeline_input.platforms:
            task = Task(
                description=f"""
                Optimize this blog post for publishing on {platform}. 
                
                ORIGINAL CONTENT:
                {content}
                
                OPTIMIZATION REQUIREMENTS FOR {platform.upper()}:
                {self._get_platform_requirements(platform)}
                
                GUIDELINES:
                - Maintain all factual content and citations
                - Adapt formatting to platform conventions
                - Optimize title and description for platform audience
                - Include relevant tags/categories for {platform}
                - Ensure content meets platform's content guidelines
                - Keep the core message and value proposition intact
                
                OUTPUT: Return the optimized content in the appropriate format for {platform}.
                """,
                expected_output=f"Content optimized for {platform} with platform-specific formatting and metadata",
                agent=self.agent
            )
            
            try:
                from crewai import Crew
                
                # Create a crew for task execution
                crew = Crew(
                    agents=[self.agent],
                    tasks=[task],
                    verbose=True
                )
                
                result = crew.kickoff()
                optimized = str(result)
                optimized_content[platform] = self._post_process_platform_content(optimized, platform)
                
            except Exception as e:
                logger.warning(f"Failed to optimize content for {platform}: {e}")
                # Fallback to basic optimization
                optimized_content[platform] = self._basic_platform_optimization(content, platform)
        
        return optimized_content
    
    def _get_platform_requirements(self, platform: str) -> str:
        """Get platform-specific formatting requirements."""
        requirements = {
            "wordpress": """
            - Use WordPress-compatible HTML/Markdown
            - Include featured image placeholder: [Featured Image]
            - Add appropriate categories and tags
            - Include excerpt (meta description)
            - Optimize for WordPress SEO
            - Use proper heading hierarchy (H1 for title, H2-H6 for sections)
            """,
            
            "medium": """
            - Use Medium's simple formatting (headers, bold, italic, quotes)
            - Include compelling subtitle
            - Add relevant Medium tags (max 5)
            - Use engaging introduction to hook readers
            - Include call-to-action at the end
            - Optimize for Medium's audience and algorithm
            """,
            
            "devto": """
            - Use Dev.to markdown format
            - Include front matter with title, description, tags, cover_image
            - Use Dev.to specific tags and series if applicable
            - Include code syntax highlighting if relevant
            - Add appropriate canonical URL
            - Optimize for developer audience
            """,
            
            "linkedin": """
            - Keep post under LinkedIn's character limit
            - Use professional tone
            - Include relevant hashtags (3-5)
            - Add compelling hook in first line
            - Include call-to-action
            - Format for LinkedIn's feed algorithm
            """,
            
            "twitter": """
            - Create thread format if content is long
            - Each tweet under 280 characters
            - Include relevant hashtags
            - Add engaging hook thread
            - Include media descriptions
            - Optimize for Twitter engagement
            """
        }
        
        return requirements.get(platform, "Follow standard web publishing best practices")
    
    def _post_process_platform_content(self, optimized_content: str, platform: str) -> str:
        """Post-process optimized content for specific platform."""
        if platform == "wordpress":
            return self._format_for_wordpress(optimized_content)
        elif platform == "medium":
            return self._format_for_medium(optimized_content)
        elif platform == "devto":
            return self._format_for_devto(optimized_content)
        elif platform == "linkedin":
            return self._format_for_linkedin(optimized_content)
        elif platform == "twitter":
            return self._format_for_twitter(optimized_content)
        else:
            return optimized_content
    
    def _format_for_wordpress(self, content: str) -> str:
        """Format content for WordPress."""
        # Add WordPress-specific formatting
        if not content.startswith("<!--"):
            content = f"<!-- wp:paragraph -->\n{content}\n<!-- /wp:paragraph -->"
        return content
    
    def _format_for_medium(self, content: str) -> str:
        """Format content for Medium."""
        # Medium uses a simpler markdown format
        # Remove complex formatting that Medium doesn't support
        import re
        content = re.sub(r'```(\w+)?\n(.*?)\n```', r'`\2`', content, flags=re.DOTALL)
        return content
    
    def _format_for_devto(self, content: str) -> str:
        """Format content for Dev.to."""
        # Ensure proper front matter format
        if not content.startswith("---"):
            title = self._extract_title(content) or "Blog Post"
            front_matter = f"""---
title: {title}
published: false
description: 
tags: 
cover_image: 
canonical_url: 
---

"""
            content = front_matter + content
        return content
    
    def _format_for_linkedin(self, content: str) -> str:
        """Format content for LinkedIn."""
        # Convert to LinkedIn post format (simpler, shorter)
        text_content = self._extract_text_from_markdown(content)
        
        # Truncate if too long
        if len(text_content) > 3000:
            text_content = text_content[:2997] + "..."
        
        return text_content
    
    def _format_for_twitter(self, content: str) -> str:
        """Format content for Twitter thread."""
        text_content = self._extract_text_from_markdown(content)
        
        # Split into tweet-sized chunks
        tweets = []
        current_tweet = ""
        
        sentences = text_content.split('. ')
        
        for sentence in sentences:
            if len(current_tweet + sentence + '. ') <= 250:  # Leave room for thread numbering
                current_tweet += sentence + '. '
            else:
                if current_tweet:
                    tweets.append(current_tweet.strip())
                current_tweet = sentence + '. '
        
        if current_tweet:
            tweets.append(current_tweet.strip())
        
        # Format as numbered thread
        thread = []
        for i, tweet in enumerate(tweets[:10], 1):  # Limit to 10 tweets
            thread.append(f"{i}/{len(tweets)} {tweet}")
        
        return "\n\n".join(thread)
    
    async def _publish_to_platform(self, platform: str, content: str, pipeline_input: PipelineInput) -> Dict[str, Any]:
        """Publish content to a specific platform."""
        platform_settings = getattr(pipeline_input, f"{platform}_settings", None)
        
        # For now, save all platforms as drafts since bridges aren't implemented
        return await self._save_platform_draft(platform, content, pipeline_input)
    
    async def _save_platform_draft(self, platform: str, content: str, pipeline_input: PipelineInput) -> Dict[str, Any]:
        """Save content as draft for manual publishing."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{platform}_{pipeline_input.topic.replace(' ', '_')}_{timestamp}.md"
        filepath = Path(settings.OUTPUT_DIR) / "drafts" / filename
        
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return {
            "platform": platform,
            "status": "draft_saved",
            "file_path": str(filepath),
            "manual_review_required": True,
            "publish_url": None
        }
    
    async def _save_local_copy(self, content: str, pipeline_input: PipelineInput) -> str:
        """Save a local copy of the content."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{pipeline_input.topic.replace(' ', '_')}_{timestamp}.md"
        filepath = Path(settings.OUTPUT_DIR) / filename
        
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        # Add metadata header
        metadata = f"""---
title: {self._extract_title(content) or pipeline_input.topic}
date: {datetime.now().isoformat()}
topic: {pipeline_input.topic}
target_audience: {pipeline_input.target_audience}
tone: {pipeline_input.tone}
platforms: {', '.join(pipeline_input.platforms)}
seo_keywords: {', '.join(pipeline_input.seo_keywords)}
---

"""
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(metadata + content)
        
        return str(filepath)
    
    async def _generate_distribution_summary(self, results: List[Dict], errors: List[str], 
                                           pipeline_input: PipelineInput) -> str:
        """Generate a distribution summary using CrewAI."""
        task = Task(
            description=f"""
            Create a concise distribution summary for this content publishing session.
            
            PUBLISHING RESULTS:
            {json.dumps(results, indent=2)}
            
            ERRORS (if any):
            {errors}
            
            ORIGINAL TOPIC: {pipeline_input.topic}
            TARGET PLATFORMS: {', '.join(pipeline_input.platforms)}
            
            Create a professional summary that includes:
            1. Overall success status
            2. Platform-by-platform results
            3. Next steps for any manual publishing required
            4. Key metrics and insights
            5. Recommendations for future publishing
            
            Keep it concise but informative.
            """,
            expected_output="Concise distribution summary with key insights and next steps",
            agent=self.agent
        )
        
        try:
            from crewai import Crew
            
            # Create a crew for task execution
            crew = Crew(
                agents=[self.agent],
                tasks=[task],
                verbose=True
            )
            
            result = crew.kickoff()
            return str(result)
        except Exception as e:
            logger.warning(f"Failed to generate summary with CrewAI: {e}")
            return self._basic_distribution_summary(results, errors, pipeline_input)
    
    def _basic_distribution_summary(self, results: List[Dict], errors: List[str], 
                                  pipeline_input: PipelineInput) -> str:
        """Generate basic distribution summary as fallback."""
        successful = len([r for r in results if r.get("status") != "error"])
        total = len(pipeline_input.platforms)
        
        summary = f"""
        Content Distribution Summary
        ============================
        
        Topic: {pipeline_input.topic}
        Platforms: {total}
        Successful: {successful}
        Errors: {len(errors)}
        
        Platform Results:
        """
        
        for result in results:
            platform = result.get("platform", "unknown")
            status = result.get("status", "unknown")
            summary += f"- {platform}: {status}\n"
        
        if errors:
            summary += "\nErrors:\n"
            for error in errors:
                summary += f"- {error}\n"
        
        return summary
    
    def _calculate_distribution_metrics(self, results: List[Dict]) -> Dict[str, Any]:
        """Calculate distribution metrics."""
        total_platforms = len(results)
        successful_platforms = len([r for r in results if r.get("status") not in ["error", "failed"]])
        draft_platforms = len([r for r in results if r.get("status") == "draft_saved"])
        
        return {
            "total_platforms": total_platforms,
            "successful_platforms": successful_platforms,
            "draft_platforms": draft_platforms,
            "success_rate": (successful_platforms / total_platforms * 100) if total_platforms > 0 else 0,
            "platforms_requiring_manual_review": draft_platforms
        }
    
    def _basic_platform_optimization(self, content: str, platform: str) -> str:
        """Basic platform optimization as fallback."""
        if platform == "twitter":
            return self._format_for_twitter(content)
        elif platform == "linkedin":
            return self._format_for_linkedin(content)
        else:
            return content
    
    def _extract_title(self, content: str) -> Optional[str]:
        """Extract title from content."""
        import re
        match = re.search(r'^# (.+)$', content, re.MULTILINE)
        if match:
            return match.group(1).strip()
        return None
    
    def _extract_text_from_markdown(self, markdown_content: str) -> str:
        """Extract plain text from markdown."""
        import re
        
        # Remove front matter
        content = re.sub(r'^---.*?---\n', '', markdown_content, flags=re.DOTALL)
        
        # Remove markdown formatting
        content = re.sub(r'#+ ', '', content)  # Headers
        content = re.sub(r'\*\*(.*?)\*\*', r'\1', content)  # Bold
        content = re.sub(r'\*(.*?)\*', r'\1', content)  # Italic
        content = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', content)  # Links
        content = re.sub(r'`([^`]+)`', r'\1', content)  # Code
        
        return content.strip()
