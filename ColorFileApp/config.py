'''
Configuration file for the Python / FastAPI project
'''

from functools import lru_cache
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict

# Defines a class containing preset configuration values, based
# on the .env file value(s) also
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file = ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    # Creates an array string, with default mode as production
    app_env: Literal["development", "production"] = "production"
    database_url: str = "sqlite:///./dev.db"
    resend_api_key: str = ""
    log_level: str = "WARNING"
    
    # Method to check if dev mode (True/False)
    @property
    def dev_mode(self) -> bool:
        return self.app_env == "development"


# Caches/gets the current config. settings values
@lru_cache
def get_settings() -> Settings:
    return Settings()