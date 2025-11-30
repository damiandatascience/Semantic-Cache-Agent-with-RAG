import os
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

# Load all environment variables (including those ignored by Pydantic)
load_dotenv()

class Settings(BaseSettings):
    # LLM Configuration
    ANALYSIS_MODEL: str = "gpt-4.1-2025-04-14"
    RESEARCH_MODEL: str = "gpt-4.1-mini-2025-04-14"

    # APIs
    OPENAI_API_KEY: str
    TAVILY_API_KEY: str
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379"
    
    # Cache Configuration
    CACHE_NAME: str = "semantic-cache"
    CACHE_DISTANCE_THRESHOLD: float = 0.3
    CACHE_TTL_SECONDS: int = 86400
    


    # App Configuration
    APP_ENV: str = "development"
    DEBUG: bool = False

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

# Singleton instance
settings = Settings()

# Architecture Notes:
# - Declarative configuration with Pydantic
# - Type validation on startup
# - Singleton pattern via module-level instantiation
# - La clase setting garantiza que la app arranque con las credenciales necesarias
