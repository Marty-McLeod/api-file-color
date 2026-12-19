'''
Configuration file for the Python / FastAPI project
'''
from functools import lru_cache
from typing import Literal
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from .utils.paths import APP_DIR

ALLOWED_EXTENSIONS = { 
    ".xml", ".json", ".txt", ".css", ".js", ".jsx", ".html",
    ".module.css", ".c", ".cpp", ".py", ".rb", ".csv" 
}
MAX_FILES = 5

# Defines a class containing preset configuration values, based
# on the .env file value(s) also
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file = APP_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    # Creates an array string with default mode as production
    # NOTE: This is overidden by any existing environment variables
    resend_api_key: str = Field(min_length=1, repr=False)
    app_env: Literal["development", "production"] = "production"
    database_url: str = f"sqlite:///./ColorFileApp/users.db"
    log_level: str = "WARNING"
    
    # Method to check if dev mode (returns True/False)
    @property
    def dev_mode(self) -> bool:
        return self.app_env == "development"


# Caches/gets the current config. settings values
@lru_cache
def get_settings() -> Settings:
    return Settings()