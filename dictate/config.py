"""Configuration loading with locked-stack defaults."""

import json
import os
from dataclasses import dataclass, field

CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json")

# Whisper model name -> MLX community repo (cached locally after first download)
WHISPER_MODELS = {
    "base": "mlx-community/whisper-base-mlx",
    "small": "mlx-community/whisper-small-mlx",
    "large-v3-turbo": "mlx-community/whisper-large-v3-turbo",
}

# Ollama cleanup models allowed by the spec
CLEANUP_MODELS = ("llama3.2:3b", "phi3:mini", "qwen2.5:7b-instruct-q4_0")


@dataclass
class Config:
    whisper_model: str = "base"
    cleanup_model: str = "llama3.2:3b"
    hotkey: str = "alt_r"  # right Option key, push-to-talk
    injection: str = "clipboard"  # "clipboard" (Cmd+V) or "unicode" (CGEventPost typing)
    min_words_for_cleanup: int = 8  # utterances shorter than this skip Ollama
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_keep_alive: str = "2m"  # let Ollama auto-unload to reclaim memory
    sample_rate: int = 16000
    restore_clipboard: bool = True

    @property
    def whisper_repo(self) -> str:
        return WHISPER_MODELS[self.whisper_model]


def load_config() -> Config:
    cfg = Config()
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH) as f:
            data = json.load(f)
        for key, value in data.items():
            if hasattr(cfg, key):
                setattr(cfg, key, value)
    if cfg.whisper_model not in WHISPER_MODELS:
        raise SystemExit(
            f"config error: whisper_model must be one of {list(WHISPER_MODELS)}, got {cfg.whisper_model!r}"
        )
    if cfg.injection not in ("clipboard", "unicode"):
        raise SystemExit(
            f"config error: injection must be 'clipboard' or 'unicode', got {cfg.injection!r}"
        )
    return cfg
