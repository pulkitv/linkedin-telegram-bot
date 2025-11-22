"""Application configuration using Pydantic settings."""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Telegram
    telegram_bot_token: str
    telegram_webhook_url: Optional[str] = None
    telegram_use_polling: bool = True
    
    # OpenAI
    openai_api_key: str
    temperature: float = 0.0
    max_tokens: int = 3000
    embedding_model: str = "text-embedding-3-large"
    generation_model: str = "gpt-4o"
    
    # Search APIs
    serpapi_api_key: str
    tavily_api_key: Optional[str] = None
    
    # LinkedIn
    linkedin_access_token: Optional[str] = None
    linkedin_organic_urn: Optional[str] = None
    linkedin_client_id: Optional[str] = None
    linkedin_client_secret: Optional[str] = None
    
    # Application Settings
    debug: bool = True
    log_level: str = "INFO"
    environment: str = "development"
    
    # Content Generation Settings
    default_tone: str = "professional"
    default_length: str = "medium"
    max_posts_per_day: int = 5
    
    # Scheduler Settings
    content_generation_schedule: str = "0 9 * * *"
    cleanup_schedule: str = "0 0 * * 0"
    
    # Storage Settings
    max_storage_size_mb: int = 1000
    
    # Rate Limiting
    requests_per_minute: int = 30
    burst_size: int = 10
    
    # General
    default_timezone: str = "Asia/Kolkata"
    max_pages_per_idea: int = 12
    max_post_chars: int = 2900
    
    # Database
    database_url: str = "sqlite:///./storage/app.db"
    
    # Storage
    storage_path: str = "./storage"
    index_path: str = "./storage/index"
    
    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()