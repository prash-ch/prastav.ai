"""Push-to-talk main loop: hold hotkey → record → VAD → whisper → Ollama → inject.

STT and the Ollama call run strictly sequentially (never concurrently) —
on 16 GB unified memory both resident at once would swap. Ollama's
keep_alive lets it unload itself between dictation turns.
"""

import queue
import signal
import sys
import threading
import time

from pynput import keyboard

from .audio import Recorder, SpeechGate
from .cleanup import Cleaner
from .config import load_config
from .inject import inject
from .permissions import require_permissions
from .stt import Transcriber


def resolve_hotkey(name: str):
    try:
        return getattr(keyboard.Key, name)
    except AttributeError:
        if len(name) == 1:
            return keyboard.KeyCode.from_char(name)
        raise SystemExit(f"config error: unknown hotkey {name!r}")


def main() -> None:
    cfg = load_config()
    require_permissions()

    print(f"Loading VAD + Whisper ({cfg.whisper_model}) …", flush=True)
    gate = SpeechGate(cfg.sample_rate)
    transcriber = Transcriber(cfg.whisper_repo)
    cleaner = Cleaner(cfg.ollama_url, cfg.cleanup_model, cfg.ollama_keep_alive)
    recorder = Recorder(cfg.sample_rate)
    hotkey = resolve_hotkey(cfg.hotkey)

    jobs: queue.Queue = queue.Queue()
    holding = threading.Event()

    def worker() -> None:
        while True:
            audio = jobs.get()
            t0 = time.time()
            speech = gate.extract_speech(audio)
            if speech.size == 0:
                print("  (no speech detected)", flush=True)
                continue
            raw = transcriber.transcribe(speech)
            if not raw:
                print("  (empty transcript)", flush=True)
                continue
            t_stt = time.time()
            words = len(raw.split())
            if words < cfg.min_words_for_cleanup:
                text, cleaned_by = raw, "raw (short utterance, Ollama skipped)"
            else:
                text = cleaner.clean(raw)
                cleaned_by = f"ollama:{cfg.cleanup_model}"
            t_llm = time.time()
            inject(text, cfg.injection, cfg.restore_clipboard)
            print(
                f"  → {text!r}\n"
                f"    [{cleaned_by}] stt {t_stt - t0:.1f}s"
                + (f", cleanup {t_llm - t_stt:.1f}s" if words >= cfg.min_words_for_cleanup else ""),
                flush=True,
            )

    threading.Thread(target=worker, daemon=True).start()

    def on_press(key) -> None:
        if key == hotkey and not holding.is_set():
            holding.set()
            recorder.start()
            print("● recording … (release to transcribe)", flush=True)

    def on_release(key) -> None:
        if key == hotkey and holding.is_set():
            holding.clear()
            audio = recorder.stop()
            print(f"○ captured {audio.size / cfg.sample_rate:.1f}s", flush=True)
            jobs.put(audio)

    # SIGTERM (from stop.sh / kill) exits through the same path as Ctrl+C,
    # so the listener and any in-flight clipboard state unwind cleanly.
    def on_sigterm(_signum, _frame) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, on_sigterm)

    print(
        f"Ready. Hold [{cfg.hotkey}] to dictate; release to insert at cursor. "
        f"Injection: {cfg.injection}. Ctrl+C to quit.",
        flush=True,
    )
    with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
        try:
            listener.join()
        except KeyboardInterrupt:
            print("\nbye", flush=True)
            sys.exit(0)


if __name__ == "__main__":
    main()
