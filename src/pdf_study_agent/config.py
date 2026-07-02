import json
import os
from pathlib import Path
from typing import Optional

CONFIG_PATH = Path.home() / ".pdf_study_agent.json"

DEFAULT_CONFIG = {
    "ollama_url": "http://localhost:11434/api/generate",
    "default_model": "dolphin-llama3:8b",
    "default_max_chars": 1500,
    "pdf_default": r"C:\Users\ffaay\Downloads\Marketing Data Science_ Modeling Techniques In Predictive -- Miller, Thomas W_ (author_) -- FT Press Analytics, 2015 -- Pearson Education, -- 9780133886559 -- fa8dce2cddbe2a69d121fd372278908e -- Anna’s Archive.pdf",
}


def load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            return DEFAULT_CONFIG.copy()
    return DEFAULT_CONFIG.copy()


def save_config(cfg: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def get(key: str) -> Optional[str]:
    return load_config().get(key)


def set(key: str, value: str) -> dict:
    cfg = load_config()
    cfg[key] = value
    save_config(cfg)
    return cfg
