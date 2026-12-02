from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), str(BASE_DIR / ".env")),
        env_prefix="HACKSNIPE_",
        extra="ignore",
    )

    gemini_api_key: str = Field(default="", validation_alias="GEMINI_API_KEY")
    db_path: str = str(BASE_DIR / "hacksnipe.db")
    fast_model: str = "gemini-3.5-flash-lite"
    reasoning_model: str = "gemini-4-hydrogen"
    real_form_url: str = (
        "https://docs.google.com/forms/d/e/1FAIpQLSf_REPLACE_WITH_REAL_PUBLIC_HACKATHON_FORM/viewform"
    )
    mock_form_base_url: str = "http://127.0.0.1:8000/mock-form"
    headless: bool = False
    online_mode: bool = False
    default_user_id: str = "default"
    session_timeout_seconds: int = 900


settings = Settings()
