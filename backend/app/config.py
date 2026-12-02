from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    app_name: str = 'Cedarline Ops API'
    database_url: str = 'sqlite+pysqlite:///./cedarline_demo.db'
    cors_origins: list[str] = ['http://localhost:3000']
    environment: str = 'development'
    reasoning_mode: str = 'scripted'
    groq_api_key: str = ''
    groq_model: str = 'llama-3.3-70b-versatile'
    # Opt-in ReAct loops for research and calendar specialists. Disabled by default.
    react_specialists_enabled: bool = False
    react_max_model_turns: int = Field(default=5, ge=2, le=6)


@lru_cache
def get_settings() -> Settings:
    return Settings()
