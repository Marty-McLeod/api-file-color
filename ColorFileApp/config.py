'''
Configuration file for the Python / FastAPI project
'''

from functools import lru_cache
from typing import Literal
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
# import os
# from dotenv import load_dotenv

# load_dotenv(".env")
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent  # project root (parent of app/)
APP_DIR = BASE_DIR / "ColorFileApp"

# Defines a class containing preset configuration values, based
# on the .env file value(s) also
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file = APP_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    # Creates an array string, with default mode as production
    resend_api_key: str = Field(min_length=1, repr=False)
    app_env: Literal["development", "production"] = "production"
    database_url: str = "sqlite:///./dev.db"
    log_level: str = "WARNING"
    
    # Method to check if dev mode (True/False)
    @property
    def dev_mode(self) -> bool:
        return self.app_env == "development"


# Caches/gets the current config. settings values
@lru_cache
def get_settings() -> Settings:
    return Settings()