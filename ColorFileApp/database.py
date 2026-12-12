from sqlalchemy import create_engine  # Opens connection/interface with DB
from sqlalchemy.orm import sessionmaker # 
from sqlalchemy.ext.declarative import declarative_base
from .config import get_settings
from .utils.paths import APP_DIR

settings = get_settings()

# SQLALCHEMY_DATABASE_URL = "sqlite:///./ColorFileApp/users.db"
SQLALCHEMY_DATABASE_URL = settings.database_url

if settings.dev_mode:
    print("(DB url:)", SQLALCHEMY_DATABASE_URL)
    
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, 
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base() # Database object base
