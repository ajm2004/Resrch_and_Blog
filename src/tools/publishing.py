"""Publishing integrations."""

import json
import logging
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class LocalPublisher:
    """Local file system publisher."""
    
    @staticmethod
    async def publish(content: str, metadata: Dict[str, Any], output_path: str) -> Dict[str, Any]:
        """Publish content to local file system."""
        try:
            # Save content
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            # Save metadata
            metadata_path = output_path.replace('.md', '_metadata.json')
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2, default=str)
            
            return {
                "status": "success",
                "content_path": output_path,
                "metadata_path": metadata_path,
                "published_at": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Local publishing failed: {e}")
            return {
                "status": "failed",
                "error": str(e)
            }

class WordPressClient:
    """WordPress REST API client."""
    
    def __init__(self, base_url: str, username: str, password: str):
        self.base_url = base_url.rstrip('/')
        self.username = username
        self.password = password
    
    async def create_post(self, title: str, content: str, status: str = "draft", 
                         tags: Optional[list] = None, categories: Optional[list] = None,
                         meta_description: Optional[str] = None) -> Dict[str, Any]:
        """Create a new WordPress post."""
        try:
            import httpx
            import base64
            
            # Prepare authentication
            credentials = base64.b64encode(
                f"{self.username}:{self.password}".encode()
            ).decode()
            
            headers = {
                "Authorization": f"Basic {credentials}",
                "Content-Type": "application/json"
            }
            
            # Prepare post data
            post_data = {
                "title": title,
                "content": content,
                "status": status,
                "excerpt": meta_description or "",
            }
            
            if tags:
                # Convert tag names to IDs (simplified - in real implementation, 
                # you'd need to fetch or create tag IDs)
                post_data["tags"] = tags
            
            # Make API request
            api_url = f"{self.base_url}/wp-json/wp/v2/posts"
            
            async with httpx.AsyncClient() as client:
                response = await client.post(api_url, json=post_data, headers=headers)
                response.raise_for_status()
                
                result = response.json()
                
                return {
                    "status": "success",
                    "post_id": result.get("id"),
                    "url": result.get("link"),
                    "edit_url": f"{self.base_url}/wp-admin/post.php?post={result.get('id')}&action=edit"
                }
                
        except Exception as e:
            logger.error(f"WordPress post creation failed: {e}")
            return {
                "status": "failed",
                "error": str(e)
            }

class MediumClient:
    """Medium API client."""
    
    def __init__(self, api_token: str):
        self.api_token = api_token
        self.base_url = "https://api.medium.com/v1"
    
    async def get_user(self) -> Dict[str, Any]:
        """Get authenticated user information."""
        try:
            import httpx
            
            headers = {
                "Authorization": f"Bearer {self.api_token}",
                "Content-Type": "application/json"
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self.base_url}/me", headers=headers)
                response.raise_for_status()
                
                return response.json()
                
        except Exception as e:
            logger.error(f"Failed to get Medium user: {e}")
            return {"error": str(e)}
    
    async def create_post(self, title: str, content: str, tags: Optional[list] = None,
                         publish_status: str = "draft") -> Dict[str, Any]:
        """Create a new Medium post."""
        try:
            import httpx
            
            # Get user ID first
            user_data = await self.get_user()
            if "error" in user_data:
                return user_data
            
            user_id = user_data["data"]["id"]
            
            headers = {
                "Authorization": f"Bearer {self.api_token}",
                "Content-Type": "application/json"
            }
            
            # Prepare post data
            post_data = {
                "title": title,
                "contentFormat": "markdown",
                "content": content,
                "publishStatus": publish_status,
            }
            
            if tags:
                post_data["tags"] = tags[:5]  # Medium allows max 5 tags
            
            # Create post
            url = f"{self.base_url}/users/{user_id}/posts"
            
            async with httpx.AsyncClient() as client:
                response = await client.post(url, json=post_data, headers=headers)
                response.raise_for_status()
                
                result = response.json()
                
                return {
                    "status": "success",
                    "post_id": result["data"]["id"],
                    "url": result["data"]["url"],
                    "publish_status": result["data"]["publishStatus"]
                }
                
        except Exception as e:
            logger.error(f"Medium post creation failed: {e}")
            return {
                "status": "failed",
                "error": str(e)
            }

class PublishingManager:
    """Unified publishing manager for multiple platforms."""
    
    def __init__(self):
        self.publishers = {}
    
    def add_wordpress(self, name: str, base_url: str, username: str, password: str):
        """Add a WordPress publisher."""
        self.publishers[name] = {
            "type": "wordpress",
            "client": WordPressClient(base_url, username, password)
        }
    
    def add_medium(self, name: str, api_token: str):
        """Add a Medium publisher."""
        self.publishers[name] = {
            "type": "medium",
            "client": MediumClient(api_token)
        }
    
    def add_local(self, name: str, output_dir: str):
        """Add a local file publisher."""
        self.publishers[name] = {
            "type": "local",
            "output_dir": output_dir
        }
    
    async def publish_to_all(self, title: str, content: str, **kwargs) -> Dict[str, Any]:
        """Publish content to all configured publishers."""
        results = {}
        
        for name, publisher in self.publishers.items():
            try:
                if publisher["type"] == "wordpress":
                    result = await publisher["client"].create_post(
                        title=title,
                        content=content,
                        **kwargs
                    )
                elif publisher["type"] == "medium":
                    result = await publisher["client"].create_post(
                        title=title,
                        content=content,
                        **kwargs
                    )
                elif publisher["type"] == "local":
                    from pathlib import Path
                    output_path = Path(publisher["output_dir"]) / f"{title.replace(' ', '_')}.md"
                    result = await LocalPublisher.publish(
                        content=content,
                        metadata={"title": title, **kwargs},
                        output_path=str(output_path)
                    )
                
                results[name] = result
                
            except Exception as e:
                logger.error(f"Publishing to {name} failed: {e}")
                results[name] = {
                    "status": "failed",
                    "error": str(e)
                }
        
        return results
