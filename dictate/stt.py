"""Speech-to-text via mlx-whisper (Apple Silicon GPU, runs from local HF cache)."""

import os

import numpy as np

# Runtime must never reach the network: models are pre-downloaded at setup.
os.environ.setdefault("HF_HUB_OFFLINE", "1")


class Transcriber:
    def __init__(self, repo: str):
        import mlx_whisper

        self._mlx_whisper = mlx_whisper
        self.repo = repo

    def transcribe(self, audio: np.ndarray) -> str:
        if audio.size == 0:
            return ""
        result = self._mlx_whisper.transcribe(
            audio, path_or_hf_repo=self.repo, language="en", fp16=True
        )
        return result["text"].strip()
