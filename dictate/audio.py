"""Mic capture (sounddevice) and silence gating (silero-vad)."""

import numpy as np
import sounddevice as sd


class Recorder:
    """Accumulates 16 kHz mono float32 audio while the hotkey is held."""

    def __init__(self, sample_rate: int):
        self.sample_rate = sample_rate
        self._chunks: list[np.ndarray] = []
        self._stream: sd.InputStream | None = None

    def start(self) -> None:
        self._chunks = []
        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="float32",
            callback=self._on_audio,
        )
        self._stream.start()

    def _on_audio(self, indata, frames, time_info, status) -> None:
        self._chunks.append(indata[:, 0].copy())

    def stop(self) -> np.ndarray:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        if not self._chunks:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(self._chunks)


class SpeechGate:
    """silero-vad: keep only speech segments, drop leading/trailing/mid silence."""

    def __init__(self, sample_rate: int):
        import torch  # silero-vad's backend; imported lazily to keep startup fast
        from silero_vad import get_speech_timestamps, load_silero_vad

        self._torch = torch
        self._get_speech_timestamps = get_speech_timestamps
        self._model = load_silero_vad()
        self.sample_rate = sample_rate

    def extract_speech(self, audio: np.ndarray) -> np.ndarray:
        """Return concatenated speech-only audio; empty array if no speech."""
        if audio.size == 0:
            return audio
        tensor = self._torch.from_numpy(audio)
        stamps = self._get_speech_timestamps(
            tensor, self._model, sampling_rate=self.sample_rate
        )
        if not stamps:
            return np.zeros(0, dtype=np.float32)
        pad = int(0.1 * self.sample_rate)  # keep a little context around segments
        parts = [
            audio[max(0, s["start"] - pad) : min(audio.size, s["end"] + pad)]
            for s in stamps
        ]
        return np.concatenate(parts)
