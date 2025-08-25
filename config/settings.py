"""Configuration management for the AI Research & Blog Writing Crew."""

import os
from pathlib import Path
from typing import Dict, Any, Optional
from pydantic import Field
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class Settings(BaseSettings):
    """Main configuration settings."""
    
    # Project paths
    PROJECT_ROOT: Path = Field(default_factory=lambda: Path.cwd())
    OUTPUTS_DIR: str = "outputs"
    OUTPUT_DIR: str = "outputs"  # Alias for compatibility
    STATE_DIR: str = "state"
    VECTOR_STORE_PATH: str = "state/vector_store"
    
    # API Keys
    GEMINI_API_KEY: Optional[str] = Field(None, env="GEMINI_API_KEY")
    TAVILY_API_KEY: Optional[str] = Field(None, env="TAVILY_API_KEY")
    SERPAPI_API_KEY: Optional[str] = Field(None, env="SERPAPI_API_KEY")
    
    # WordPress Configuration
    WP_BASE_URL: Optional[str] = Field(None, env="WP_BASE_URL")
    WP_USERNAME: Optional[str] = Field(None, env="WP_USERNAME")
    WP_APP_PASSWORD: Optional[str] = Field(None, env="WP_APP_PASSWORD")
    
    # Medium Configuration
    MEDIUM_API_TOKEN: Optional[str] = Field(None, env="MEDIUM_API_TOKEN")
    
    # Model Configuration
    DEFAULT_MODEL: str = Field("gemini-1.5-flash", env="DEFAULT_MODEL")  # Use more stable flash model
    FAST_MODEL: str = Field("gemini-1.5-flash", env="FAST_MODEL")
    TEMPERATURE: float = Field(0.7, env="TEMPERATURE")  # Slightly higher temperature
    TOP_P: float = Field(0.9, env="TOP_P")
    MAX_OUTPUT_TOKENS: int = Field(2000, env="MAX_OUTPUT_TOKENS")
    
    # Research Configuration
    MAX_RESEARCH_TASKS: int = Field(8, env="MAX_RESEARCH_TASKS")
    MAX_RUNTIME_MINUTES: int = Field(20, env="MAX_RUNTIME_MINUTES")
    MINIMUM_CONFIDENCE: float = Field(0.65, env="MINIMUM_CONFIDENCE")
    SOURCE_RECENCY_MONTHS: int = Field(18, env="SOURCE_RECENCY_MONTHS")
    
    # Content Quality Thresholds
    READABILITY_TARGET: int = Field(60, env="READABILITY_TARGET")
    MAX_PASSIVE_VOICE_PCT: int = Field(10, env="MAX_PASSIVE_VOICE_PCT")
    AVG_SENTENCE_LENGTH: int = Field(22, env="AVG_SENTENCE_LENGTH")
    PLAGIARISM_THRESHOLD_PCT: int = Field(10, env="PLAGIARISM_THRESHOLD_PCT")
    
    # Logging
    LOG_LEVEL: str = Field("INFO", env="LOG_LEVEL")
    LOG_FILE: str = Field("logs/pipeline.log", env="LOG_FILE")
    
    class Config:
        env_file = ".env"
        case_sensitive = True
    
    @property
    def outputs_path(self) -> Path:
        """Get the outputs directory path."""
        return self.PROJECT_ROOT / self.OUTPUTS_DIR
    
    @property
    def state_path(self) -> Path:
        """Get the state directory path."""
        return self.PROJECT_ROOT / self.STATE_DIR
    
    @property
    def vector_store_full_path(self) -> Path:
        """Get the full vector store path."""
        return self.PROJECT_ROOT / self.VECTOR_STORE_PATH
    
    def ensure_directories(self) -> None:
        """Ensure all required directories exist."""
        self.outputs_path.mkdir(parents=True, exist_ok=True)
        self.state_path.mkdir(parents=True, exist_ok=True)
        self.vector_store_full_path.mkdir(parents=True, exist_ok=True)
        
        # Create logs directory if logging to file
        if "/" in self.LOG_FILE or "\\" in self.LOG_FILE:
            log_dir = Path(self.LOG_FILE).parent
            log_dir.mkdir(parents=True, exist_ok=True)
    
    def get_model_config(self, model_type: str = "default") -> Dict[str, Any]:
        """Get model configuration."""
        model_name = self.DEFAULT_MODEL if model_type == "default" else self.FAST_MODEL
        
        return {
            "model": model_name,
            "temperature": self.TEMPERATURE,
            "top_p": self.TOP_P,
            "max_output_tokens": self.MAX_OUTPUT_TOKENS
        }
    
    def get_search_config(self) -> Dict[str, Any]:
        """Get search API configuration."""
        config = {}
        
        if self.TAVILY_API_KEY:
            config["tavily"] = {"api_key": self.TAVILY_API_KEY}
        
        if self.SERPAPI_API_KEY:
            config["serpapi"] = {"api_key": self.SERPAPI_API_KEY}
        
        return config
    
    def get_publishing_config(self) -> Dict[str, Any]:
        """Get publishing configuration."""
        config = {}
        
        if all([self.WP_BASE_URL, self.WP_USERNAME, self.WP_APP_PASSWORD]):
            config["wordpress"] = {
                "base_url": self.WP_BASE_URL,
                "username": self.WP_USERNAME,
                "password": self.WP_APP_PASSWORD
            }
        
        if self.MEDIUM_API_TOKEN:
            config["medium"] = {
                "api_token": self.MEDIUM_API_TOKEN
            }
        
        return config

# Global settings instance
settings = Settings()

# Ensure directories exist on import
settings.ensure_directories()
