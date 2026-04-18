"""
Configuration settings for the Plate Workloads MCP Server.
Loads settings from environment variables or .env file.
"""
import os
from pathlib import Path
from pydantic import BaseModel

# Try to load .env file if it exists
try:
    from dotenv import load_dotenv
    
    # Look for .env in the package directory first, then current directory
    env_paths = [
        Path(__file__).parent.parent.parent / ".env",  # Project root
        Path.cwd() / ".env",  # Current directory
    ]
    
    for env_path in env_paths:
        if env_path.exists():
            load_dotenv(env_path)
            break
except ImportError:
    # python-dotenv not installed, rely on environment variables
    pass


class Settings(BaseModel):
    """Configuration settings loaded from environment variables."""
    
    # Plate Workloads API URL
    plate_workloads_api_url: str = os.getenv("PLATE_WORKLOADS_API_URL", "http://localhost:8088")
    
    # Request timeout in seconds
    request_timeout: int = int(os.getenv("REQUEST_TIMEOUT", "30"))
    
    # Authentication settings for machine-to-machine access
    auth_enabled: bool = os.getenv("AUTH_ENABLED", "true").lower() in ("true", "1", "yes")
    
    # Option 1: API Key based auth (simple)
    api_key: str = os.getenv("PLATE_API_KEY", "")
    
    # Option 2: OAuth Client Credentials (machine-to-machine)
    oauth_client_id: str = os.getenv("OAUTH_CLIENT_ID", "")
    oauth_client_secret: str = os.getenv("OAUTH_CLIENT_SECRET", "")
    oauth_token_url: str = os.getenv("OAUTH_TOKEN_URL", "http://localhost:9000/application/o/token/")
    oauth_scope: str = os.getenv("OAUTH_SCOPE", "")
    
    # Option 3: Service Account JWT (pre-signed token)
    service_token: str = os.getenv("SERVICE_TOKEN", "")
    
    # Debug mode
    debug: bool = os.getenv("DEBUG", "false").lower() in ("true", "1", "yes")


# Global settings instance
settings = Settings()
