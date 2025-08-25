"""Publisher agent implementation."""

import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional

from config.settings import settings
from config.models import BlogPost, SEOReport, PublishResult

logger = logging.getLogger(__name__)

class PublisherAgent:
    """AI agent responsible for formatting and publishing content."""
    
    def __init__(self):
        self._llm_client = None
    
    @property
    def llm_client(self):
        """Lazy initialization of LLM client."""
        if self._llm_client is None:
            import google.generativeai as genai
            genai.configure(api_key=settings.GEMINI_API_KEY)
            self._llm_client = genai.GenerativeModel(settings.FAST_MODEL)
        return self._llm_client
    
    async def publish(self, blog_post: BlogPost, seo_report: SEOReport, 
                     platform: str, config: Dict[str, Any]) -> PublishResult:
        """Publish content to a specific platform."""
        logger.info(f"Publishing to {platform}")
        
        try:
            if platform == "wordpress":
                return await self._publish_to_wordpress(blog_post, seo_report, config)
            elif platform == "medium":
                return await self._publish_to_medium(blog_post, seo_report, config)
            else:
                return await self._save_locally(blog_post, seo_report, platform)
                
        except Exception as e:
            logger.error(f"Publishing to {platform} failed: {e}")
            return PublishResult(
                status="failed",
                platform=platform,
                error_message=str(e)
            )
    
    async def _publish_to_wordpress(self, blog_post: BlogPost, seo_report: SEOReport, 
                                   config: Dict[str, Any]) -> PublishResult:
        """Publish to WordPress using REST API."""
        try:
            import httpx
            import base64
            
            # Prepare authentication
            credentials = base64.b64encode(
                f"{config['username']}:{config['password']}".encode()
            ).decode()
            
            headers = {
                "Authorization": f"Basic {credentials}",
                "Content-Type": "application/json"
            }
            
            # Prepare post data
            post_data = {
                "title": blog_post.title,
                "content": self._convert_markdown_to_html(blog_post.content),
                "status": "draft",  # Create as draft for review
                "excerpt": blog_post.meta_description,
                "tags": blog_post.tags,
                "meta": {
                    "seo_description": blog_post.meta_description
                }
            }
            
            # Make API request
            api_url = f"{config['base_url']}/wp-json/wp/v2/posts"
            
            async with httpx.AsyncClient() as client:
                response = await client.post(api_url, json=post_data, headers=headers)
                response.raise_for_status()
                
                result_data = response.json()
                
                return PublishResult(
                    status="success",
                    platform="wordpress",
                    url=result_data.get("link"),
                    post_id=str(result_data.get("id")),
                    published_at=datetime.utcnow()
                )
                
        except ImportError:
            return PublishResult(
                status="failed",
                platform="wordpress",
                error_message="httpx library not available"
            )
        except Exception as e:
            logger.error(f"WordPress publishing failed: {e}")
            return PublishResult(
                status="failed",
                platform="wordpress",
                error_message=str(e)
            )
    
    async def _publish_to_medium(self, blog_post: BlogPost, seo_report: SEOReport, 
                                config: Dict[str, Any]) -> PublishResult:
        """Publish to Medium using API."""
        try:
            import httpx
            
            headers = {
                "Authorization": f"Bearer {config['api_token']}",
                "Content-Type": "application/json"
            }
            
            # Get user ID first
            user_url = "https://api.medium.com/v1/me"
            
            async with httpx.AsyncClient() as client:
                user_response = await client.get(user_url, headers=headers)
                user_response.raise_for_status()
                user_data = user_response.json()
                user_id = user_data["data"]["id"]
                
                # Prepare post data
                post_data = {
                    "title": blog_post.title,
                    "contentFormat": "markdown",
                    "content": blog_post.content,
                    "publishStatus": "draft",  # Create as draft
                    "tags": blog_post.tags[:5],  # Medium allows max 5 tags
                }
                
                # Create post
                post_url = f"https://api.medium.com/v1/users/{user_id}/posts"
                post_response = await client.post(post_url, json=post_data, headers=headers)
                post_response.raise_for_status()
                
                result_data = post_response.json()
                
                return PublishResult(
                    status="success",
                    platform="medium",
                    url=result_data["data"]["url"],
                    post_id=result_data["data"]["id"],
                    published_at=datetime.utcnow()
                )
                
        except ImportError:
            return PublishResult(
                status="failed",
                platform="medium",
                error_message="httpx library not available"
            )
        except Exception as e:
            logger.error(f"Medium publishing failed: {e}")
            return PublishResult(
                status="failed",
                platform="medium",
                error_message=str(e)
            )
    
    async def _save_locally(self, blog_post: BlogPost, seo_report: SEOReport, 
                           platform: str) -> PublishResult:
        """Save content locally as fallback."""
        try:
            # Save final post
            final_path = settings.outputs_path / f"final_post_{platform}.md"
            with open(final_path, 'w', encoding='utf-8') as f:
                f.write(blog_post.content)
            
            # Save publishing metadata
            metadata = {
                "title": blog_post.title,
                "meta_description": blog_post.meta_description,
                "tags": blog_post.tags,
                "keywords": blog_post.keywords,
                "word_count": blog_post.word_count,
                "estimated_reading_time": blog_post.estimated_reading_time,
                "seo_score": seo_report.seo_score,
                "created_at": blog_post.created_at.isoformat(),
                "platform": platform
            }
            
            metadata_path = settings.outputs_path / f"post_metadata_{platform}.json"
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2)
            
            return PublishResult(
                status="saved_locally",
                platform=platform,
                url=str(final_path),
                published_at=datetime.utcnow()
            )
            
        except Exception as e:
            logger.error(f"Local save failed: {e}")
            return PublishResult(
                status="failed",
                platform=platform,
                error_message=str(e)
            )
    
    def _convert_markdown_to_html(self, markdown_content: str) -> str:
        """Convert markdown to HTML for platforms that need it."""
        try:
            import markdown
            
            # Remove front matter
            import re
            content = re.sub(r'^---.*?---\n', '', markdown_content, flags=re.DOTALL)
            
            # Convert to HTML
            html_content = markdown.markdown(content, extensions=['extra', 'codehilite'])
            
            return html_content
            
        except ImportError:
            # Fallback: basic markdown to HTML conversion
            return self._basic_markdown_to_html(markdown_content)
    
    def _basic_markdown_to_html(self, markdown_content: str) -> str:
        """Basic markdown to HTML conversion."""
        import re
        
        # Remove front matter
        content = re.sub(r'^---.*?---\n', '', markdown_content, flags=re.DOTALL)
        
        # Convert headers
        content = re.sub(r'^# (.+)$', r'<h1>\1</h1>', content, flags=re.MULTILINE)
        content = re.sub(r'^## (.+)$', r'<h2>\1</h2>', content, flags=re.MULTILINE)
        content = re.sub(r'^### (.+)$', r'<h3>\1</h3>', content, flags=re.MULTILINE)
        
        # Convert bold and italic
        content = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', content)
        content = re.sub(r'\*(.+?)\*', r'<em>\1</em>', content)
        
        # Convert links
        content = re.sub(r'\[([^\]]+)\]\(([^\)]+)\)', r'<a href="\2">\1</a>', content)
        
        # Convert paragraphs
        paragraphs = content.split('\n\n')
        html_paragraphs = []
        for para in paragraphs:
            para = para.strip()
            if para and not para.startswith('<'):
                html_paragraphs.append(f'<p>{para}</p>')
            elif para:
                html_paragraphs.append(para)
        
        return '\n\n'.join(html_paragraphs)
    
    async def format_for_platform(self, blog_post: BlogPost, platform: str) -> str:
        """Format content specifically for a platform."""
        
        if platform == "wordpress":
            # WordPress prefers HTML
            return self._convert_markdown_to_html(blog_post.content)
        
        elif platform == "medium":
            # Medium uses markdown
            return blog_post.content
        
        else:
            # Default to markdown
            return blog_post.content
