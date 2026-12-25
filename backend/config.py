"""Settings, read from environment variables or a .env file. See .env.example."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    classifier_path: Path = ROOT / "models" / "classifier" / "weights" / "best_model_robust.pt"
    segmenter_path: Path = ROOT / "models" / "segmenter" / "weights" / "best_unet.pt"
    database_url: str = f"sqlite:///{(ROOT / 'data' / 'neuroscandx.db').as_posix()}"
    secure_cookies: bool = False
    device: str = "cpu"
    frontend_origin: str = "http://localhost:5173"
    requests_per_minute: int = 20
    analyses_at_once: int = 2
