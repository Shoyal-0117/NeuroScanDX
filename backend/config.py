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
    # Receiving scans from MRI machines. 0 keeps it off. 11112 is the usual port.
    dicom_port: int = 0
    dicom_host: str = "127.0.0.1"  # this computer only
    # Pictures for the "Send a test scan" button. Without them the button is hidden.
    demo_scan_folder: Path = ROOT / "data" / "demo_scan"
