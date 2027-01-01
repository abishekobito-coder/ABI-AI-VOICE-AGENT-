"""Lightweight configuration manager for SkyBrain Desktop Agent."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Any

CONFIG_PATH = Path(__file__).resolve().parent / "config.json"

DEFAULT_MODELS: Dict[str, str] = {
    "ai_studio": "gemini-2.5-flash",
    "nvidia": "nvidia/nemotron-3.5-lightning-30b-a3b",
    "custom": "gpt-4o-mini",
}

PRESET_MODELS: Dict[str, list[str]] = {
    "ai_studio": [
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-2.5-pro",
    ],
    "nvidia": [
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        "meta/llama-3.2-90b-vision-instruct",
        "meta/llama-3.2-11b-vision-instruct",
        "nvidia/llama-3.1-nemotron-nano-vl-8b-v1",
        "google/gemma-3-27b-it",
    ],
    "custom": [
        "gpt-4o-mini",
    ],
}


@dataclass
class AppConfig:
    """User settings persisted locally in config.json."""

    provider: str = "auto"  # "auto" (both) | "ai_studio" | "nvidia" | "custom"
    ai_studio_api_key: str = ""
    nvidia_api_key: str = ""
    custom_api_key: str = ""
    custom_base_url: str = "https://openrouter.ai/api/v1"

    ai_studio_model: str = DEFAULT_MODELS["ai_studio"]
    nvidia_model: str = DEFAULT_MODELS["nvidia"]
    custom_model: str = DEFAULT_MODELS["custom"]

    max_steps: int = 18
    step_delay: float = 0.2
    image_max_width: int = 1024
    jpeg_quality: int = 55
    hide_during_capture: bool = True
    allow_shell: bool = True
    always_on_top: bool = True
    voice_reply: bool = True

    def active_api_key(self) -> str:
        """Return API key for active provider, falling back to env vars."""
        if self.provider == "auto":
            return (
                self.ai_studio_api_key.strip()
                or os.environ.get("GEMINI_API_KEY", "").strip()
                or os.environ.get("GOOGLE_API_KEY", "").strip()
                or self.nvidia_api_key.strip()
                or os.environ.get("NVIDIA_API_KEY", "").strip()
            )
        if self.provider == "ai_studio":
            return (
                self.ai_studio_api_key.strip()
                or os.environ.get("GEMINI_API_KEY", "").strip()
                or os.environ.get("GOOGLE_API_KEY", "").strip()
            )
        if self.provider == "nvidia":
            return (
                self.nvidia_api_key.strip()
                or os.environ.get("NVIDIA_API_KEY", "").strip()
            )
        return self.custom_api_key.strip()

    def active_model(self) -> str:
        """Return model ID for the active provider."""
        if self.provider == "auto":
            return f"{self.ai_studio_model or DEFAULT_MODELS['ai_studio']} + {self.nvidia_model or DEFAULT_MODELS['nvidia']}"
        if self.provider == "ai_studio":
            return self.ai_studio_model.strip() or DEFAULT_MODELS["ai_studio"]
        if self.provider == "nvidia":
            return self.nvidia_model.strip() or DEFAULT_MODELS["nvidia"]
        return self.custom_model.strip() or DEFAULT_MODELS["custom"]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def load_config(path: Path = CONFIG_PATH) -> AppConfig:
    """Load config from disk, returning defaults if missing or invalid."""
    if not path.exists():
        return AppConfig()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        valid_fields = AppConfig.__dataclass_fields__.keys()
        filtered = {k: v for k, v in raw.items() if k in valid_fields}
        cfg = AppConfig(**filtered)
        # Self-heal if an older session wrote the combined "A + B" Auto label into a single model field.
        if " + " in cfg.ai_studio_model or not cfg.ai_studio_model.strip():
            cfg.ai_studio_model = DEFAULT_MODELS["ai_studio"]
        if " + " in cfg.nvidia_model or not cfg.nvidia_model.strip():
            cfg.nvidia_model = DEFAULT_MODELS["nvidia"]
        if " + " in cfg.custom_model or not cfg.custom_model.strip():
            cfg.custom_model = DEFAULT_MODELS["custom"]
        return cfg
    except (OSError, json.JSONDecodeError, TypeError):
        return AppConfig()


def save_config(cfg: AppConfig, path: Path = CONFIG_PATH) -> None:
    """Save config to disk cleanly."""
    path.write_text(
        json.dumps(cfg.to_dict(), indent=2),
        encoding="utf-8",
    )
