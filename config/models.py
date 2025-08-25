"""Data models and schemas for the AI Research & Blog Writing Crew."""

from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field, HttpUrl
from enum import Enum

class SourceReputation(str, Enum):
    """Source reputation levels."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"

class TaskStatus(str, Enum):
    """Task execution status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"

class ContentQuality(str, Enum):
    """Content quality levels."""
    EXCELLENT = "excellent"
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"

class Source(BaseModel):
    """Research source model."""
    title: str
    url: HttpUrl
    site: str
    reputation: SourceReputation = SourceReputation.UNKNOWN
    date: Optional[datetime] = None
    key_findings: List[str] = Field(default_factory=list)
    content_snippet: Optional[str] = None
    confidence_score: float = Field(0.0, ge=0.0, le=1.0)

class ResearchBrief(BaseModel):
    """Research brief output model."""
    topic: str
    sub_questions: List[str] = Field(default_factory=list)
    sources: List[Source] = Field(default_factory=list)
    insights: List[str] = Field(default_factory=list)
    contradictions: List[str] = Field(default_factory=list)
    outline: List[str] = Field(default_factory=list)
    data_gaps: List[str] = Field(default_factory=list)
    recommended_keywords: List[str] = Field(default_factory=list)
    confidence_score: float = Field(0.0, ge=0.0, le=1.0)
    created_at: datetime = Field(default_factory=datetime.utcnow)

class ContentMetrics(BaseModel):
    """Content quality metrics."""
    word_count: int = 0
    readability_score: float = 0.0
    passive_voice_percentage: float = 0.0
    avg_sentence_length: float = 0.0
    keyword_density: Dict[str, float] = Field(default_factory=dict)
    plagiarism_score: float = 0.0
    citation_count: int = 0

class SEOReport(BaseModel):
    """SEO analysis report."""
    title_optimization: Dict[str, Any] = Field(default_factory=dict)
    meta_description: str = ""
    keyword_placement: Dict[str, List[str]] = Field(default_factory=dict)
    header_structure: List[str] = Field(default_factory=list)
    internal_links: List[str] = Field(default_factory=list)
    readability_score: float = 0.0
    seo_score: float = 0.0
    recommendations: List[str] = Field(default_factory=list)

class BlogPost(BaseModel):
    """Blog post model."""
    title: str
    content: str
    meta_description: str = ""
    tags: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    author: str = "AI Research Crew"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    word_count: int = 0
    estimated_reading_time: int = 0  # in minutes

class PublishingResult(BaseModel):
    """Publishing result model for multi-platform publishing."""
    success: bool
    platform_results: List[Dict[str, Any]] = Field(default_factory=list)
    local_path: str = ""
    errors: List[str] = Field(default_factory=list)
    summary: str = ""
    distribution_metrics: Dict[str, Any] = Field(default_factory=dict)

class PipelineResult(BaseModel):
    """Complete pipeline execution result."""
    success: bool
    research_brief: Optional[ResearchBrief] = None
    blog_post: Optional[BlogPost] = None
    content_metrics: Optional[ContentMetrics] = None
    seo_report: Optional[SEOReport] = None
    publishing_result: Optional[PublishingResult] = None
    
    # Execution tracking
    pipeline_duration: float = 0.0  # in seconds
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    error_message: Optional[str] = None

class PlatformSettings(BaseModel):
    """Platform-specific publishing settings."""
    enabled: bool = True
    auto_publish: bool = False
    tags: List[str] = Field(default_factory=list)
    categories: List[str] = Field(default_factory=list)
    custom_settings: Dict[str, Any] = Field(default_factory=dict)

class PublishResult(BaseModel):
    """Publishing result model."""
    status: str
    platform: Optional[str] = None
    url: Optional[HttpUrl] = None
    post_id: Optional[str] = None
    error_message: Optional[str] = None
    published_at: Optional[datetime] = None

class PipelineInput(BaseModel):
    """Main pipeline input model."""
    topic: str
    tone: str = "professional and informative"
    target_audience: str = "general readers"
    length_words: int = 1000
    seo_keywords: List[str] = Field(default_factory=list)
    platforms: List[str] = Field(default_factory=list)  # Publishing platforms
    
    # Optional overrides
    max_sources: int = 8
    source_types: List[str] = Field(default_factory=lambda: ["news", "blogs", "reports", "academic"])
    exclude_domains: List[str] = Field(default_factory=list)
    
    class Config:
        schema_extra = {
            "example": {
                "topic": "AI trends in 2025",
                "tone": "pragmatic and insightful",
                "target_audience": "tech leaders and product managers",
                "length_words": 1200,
                "seo_keywords": ["AI roadmap 2025", "enterprise AI trends", "LLM cost control"]
            }
        }

class PipelineOutput(BaseModel):
    """Main pipeline output model."""
    research_brief: ResearchBrief
    blog_post: BlogPost
    content_metrics: ContentMetrics
    seo_report: SEOReport
    publish_results: List[PublishResult] = Field(default_factory=list)
    
    # File paths
    research_brief_path: str
    draft_path: str
    final_path: str
    seo_report_path: str
    
    # Execution metrics
    total_execution_time: float = 0.0  # in seconds
    research_time: float = 0.0
    writing_time: float = 0.0
    editing_time: float = 0.0
    publishing_time: float = 0.0
    
    created_at: datetime = Field(default_factory=datetime.utcnow)

class Task(BaseModel):
    """BabyAGI task model."""
    id: str
    description: str
    status: TaskStatus = TaskStatus.PENDING
    priority: int = 1
    dependencies: List[str] = Field(default_factory=list)
    result: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    @property
    def execution_time(self) -> Optional[float]:
        """Get task execution time in seconds."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None

class AgentConfig(BaseModel):
    """Agent configuration model."""
    name: str
    role: str
    model: str = "gemini-1.5-pro"
    temperature: float = 0.6
    tools: List[str] = Field(default_factory=list)
    system_prompt: str = ""
    constraints: Dict[str, Any] = Field(default_factory=dict)
    
class WorkflowStep(BaseModel):
    """Workflow step configuration."""
    step: str
    agent: str
    input_paths: List[str] = Field(default_factory=list)
    output_paths: List[str] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)
    
class WorkflowConfig(BaseModel):
    """Complete workflow configuration."""
    agents: List[AgentConfig]
    steps: List[WorkflowStep]
    global_settings: Dict[str, Any] = Field(default_factory=dict)
