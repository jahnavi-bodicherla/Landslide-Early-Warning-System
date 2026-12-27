"""Configuration. No credentials are hardcoded; everything comes from the
environment or from a local .env file (see .env.example)."""

from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BACKEND_DIR / ".env"


def _load_env_file(path: Path) -> None:
    """Minimal .env reader so the project needs no extra dependency."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file(ENV_FILE)


class Settings:
    app_name: str = "NER Landslide Early Warning System"
    version: str = "1.0.0-prototype"
    mongodb_uri: str = os.getenv("MONGODB_URI", "")
    database_name: str = os.getenv("DATABASE_NAME", "ner_landslide")
    mongo_timeout_ms: int = int(os.getenv("MONGO_TIMEOUT_MS", "1500"))
    cors_origins: list[str] = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if o.strip()
    ]
    seed: int = int(os.getenv("SIMULATION_SEED", "2026"))
    data_source_label: str = os.getenv("DATA_SOURCE_LABEL", "SIMULATION")


settings = Settings()
