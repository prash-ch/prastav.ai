# Prastav.ai — Offline Push-to-Talk Dictation for macOS

*Prastav (प्रस्ताव) — Sanskrit for "the putting forth of words," from* pra-
*(forth) +* stu *(to utter).*

Hold a key, speak, release — clean, punctuated text appears wherever your
cursor is. The same experience as cloud AI dictation tools, but **everything
runs on your own Mac**: your voice never leaves the machine, no account, no
subscription, works with Wi-Fi off.

Built and tested on an Apple Silicon M1 Pro with 16 GB RAM, macOS 26.
Day-to-day instructions (start/stop, using with Mail, troubleshooting) are in
[USAGE.md](USAGE.md).

---

## How it works — the big picture

When you hold the hotkey and speak, your audio passes through five stages,
one after another:

```
 ┌────────────┐   ┌───────────┐   ┌─────────────┐   ┌─────────────┐   ┌────────────┐
 │ 1. HOTKEY  │ → │ 2. RECORD │ → │ 3. TRIM     │ → │ 4. SPEECH   │ → │ 5. CLEAN & │
 │ hold ⌥ to  │   │ mic audio │   │ SILENCE     │   │ TO TEXT     │   │ INSERT     │
 │ start/stop │   │ 16 kHz    │   │ (VAD)       │   │ (Whisper)   │   │ (LLM+paste)│
 └────────────┘   └───────────┘   └─────────────┘   └─────────────┘   └────────────┘
```

An example, start to finish:

| Stage | What happens |
|---|---|
| You say | *"um so like, I want to, uh, refactor this function"* |
| Whisper hears | `UM so like. I want to refactor this function.` |
| LLM cleans | `I want to refactor this function.` |
| You get | That sentence, typed at your cursor. |

## Tech stack

| Layer | Tool | Why this one |
|---|---|---|
| Language | Python 3.13 | Everything below has a mature Python binding; no compilation step anywhere. |
| Hotkey listening | [pynput](https://pynput.readthedocs.io/) | Cross-app global keyboard listener; the standard choice on macOS (uses a Quartz event tap under the hood). |
| Mic capture | [sounddevice](https://python-sounddevice.readthedocs.io/) | Thin wrapper over PortAudio; streams the mic as NumPy arrays at exactly the 16 kHz mono format Whisper wants. |
| Silence trimming | [silero-vad](https://github.com/snakers4/silero-vad) | Small neural voice-activity detector; cuts the dead air before/after/between words so Whisper only processes actual speech. |
| Speech-to-text | [mlx-whisper](https://pypi.org/project/mlx-whisper/) | OpenAI's Whisper model running on Apple's MLX framework — uses the M1's GPU natively, installs with pip, no C++ build. |
| Text cleanup | [Ollama](https://ollama.com/) + `llama3.2:3b` | A small local LLM strips filler words and fixes punctuation. Ollama serves it over `localhost` and unloads it when idle. |
| Text insertion | pyperclip + pynput / Quartz | Puts the text on the clipboard and presses Cmd+V for you (most reliable in terminals); a config flag switches to direct character typing via Quartz `CGEventPost`. |

## Design choices (and the reasoning)

**Why not one model that does everything?** No local model both listens and
writes well at this size. Whisper is excellent at *hearing* but outputs
exactly what you said, fillers included. An LLM is good at *editing* but
can't hear. So: two small specialists in a row, instead of one giant
generalist that wouldn't fit in 16 GB.

**Sequential, never parallel (the memory rule).** 16 GB of unified memory is
shared between macOS, your apps, and both models. Running Whisper and the
LLM at the same time would force swapping and stutter. The pipeline
therefore runs strictly one stage at a time, and Ollama is configured with
`keep_alive: "2m"` so the LLM unloads itself two minutes after your last
dictation, giving the memory back.

**Short utterances skip the LLM (the latency rule).** If the transcript is
under 8 words ("yes do it", "run the tests"), there's little to clean and
the LLM round-trip isn't worth the wait — the raw Whisper text is inserted
immediately. Configurable via `min_words_for_cleanup`.

**Clipboard-paste is the default insertion, not typing.** Terminals
(including the Claude Code CLI) handle a paste far more reliably than a
storm of synthetic keystrokes. Your previous clipboard contents are saved
and restored afterwards. If an app rejects pasting, set
`"injection": "unicode"` in the config to type characters directly instead.

**The LLM is caged, not trusted.** Small models love to *answer* what you
said instead of editing it ("...refactor this function" → helpful
refactoring advice). Three defenses in `cleanup.py`: a system prompt that
says the text is data, never a request; three example edit pairs sent as
fake chat history so the model sees the pattern, not just instructions; and
a length guard — if the "cleaned" text comes back suspiciously longer than
the input, it's discarded and the raw transcript is used.

**Fail loud, run dark.** At startup the app checks the three macOS
permissions it needs (Microphone, Accessibility, Input Monitoring) and exits
with instructions if any is missing — no silent half-working state. At
runtime it sets `HF_HUB_OFFLINE=1` so the Whisper loader cannot phone home,
and the only network socket it ever opens is to Ollama at `127.0.0.1`.

## Where the two models actually live (and how to check)

The Whisper model and the cleanup LLM are loaded completely differently —
worth understanding so "is it running?" has the right answer.

| | Whisper (`mlx-whisper`) | Cleanup LLM (Ollama) |
|---|---|---|
| Runs as | A variable inside `dictate`'s own Python process | An independent, separate server process (`ollama serve`) |
| How it's loaded | Automatically, the first time `mlx_whisper.transcribe()` runs — internally it calls a `ModelHolder.get_model()` that loads the model once and caches it in a class attribute for reuse on every later dictation | Automatically, the first time `cleanup.py` calls Ollama's `/api/chat` endpoint |
| Stays loaded | As long as the `python -m dictate` process is alive | Until `keep_alive` (2 min, see below) after the *last* request — independent of whether `dictate` is running at all |
| How to check it's loaded | No CLI for this — there's nothing to list, since it's just memory inside the dictate process. Proxy check: is the process alive? (`ps aux \| grep -i dictate`) | `ollama ps` — shows models currently resident in memory with a live countdown to unload |
| How to see what's installed on disk (not necessarily loaded) | `ls ~/.cache/huggingface/hub` (Whisper models live here after the one-time download) | `ollama list` (shows everything ever `ollama pull`ed) |

The practical difference: killing the `dictate` process instantly frees the
Whisper model's memory (it was never anywhere else). Killing `dictate` does
**not** free the Ollama model — Ollama keeps running as its own background
service regardless, and only unloads `llama3.2:3b` on its own `keep_alive`
timer (or if you run `ollama stop llama3.2:3b` yourself).

## Code tour — file by file

```
prastav.ai/
├── config.json          ← your settings (edit this, restart the app)
├── dictate/
│   ├── app.py           ← main loop: wires everything together
│   ├── config.py        ← loads config.json, defines defaults & model names
│   ├── permissions.py   ← startup checks for the 3 macOS permissions
│   ├── audio.py         ← Recorder (mic) + SpeechGate (silence trimming)
│   ├── stt.py           ← Transcriber: audio in → text out (mlx-whisper)
│   ├── cleanup.py       ← Cleaner: raw text → polished text (via Ollama)
│   └── inject.py        ← puts the final text at your cursor
└── USAGE.md             ← how to start/stop and use it day to day
```

**`app.py`** — the conductor. Registers the hotkey with pynput. On key-down
it starts the `Recorder`; on key-up it stops recording and hands the audio
to a background worker thread (so the hotkey stays responsive while
processing runs). The worker walks the stages in order: SpeechGate →
Transcriber → (Cleaner, if ≥8 words) → inject, and logs each result with
timings.

**`audio.py`** — two classes. `Recorder` opens a 16 kHz mono microphone
stream and appends each incoming chunk to a list while the key is held;
`stop()` concatenates them into one NumPy array. `SpeechGate` runs
silero-vad over that array, gets back timestamps of where speech actually
occurred, and returns only those slices (with 0.1 s of padding so words
aren't clipped).

**`stt.py`** — wraps `mlx_whisper.transcribe()`. Takes the NumPy audio
directly (no temp files, no ffmpeg), returns the text. The model weights
live in a local cache after the one-time setup download; `HF_HUB_OFFLINE=1`
guarantees no download is ever attempted at runtime.

**`cleanup.py`** — builds a chat request for Ollama: system prompt + three
example (messy → clean) pairs + your transcript, temperature 0 for
deterministic edits. Any failure — Ollama not running, timeout, chatty
output — falls back to the raw transcript, so dictation always produces
*something*.

**`inject.py`** — saves your clipboard, copies the text, simulates Cmd+V,
restores the clipboard. The alternative `unicode` path builds Quartz
keyboard events carrying 16-character chunks of the text and posts them to
the system, typing without touching the clipboard at all.

**`permissions.py`** — asks macOS directly: `AXIsProcessTrusted()` for
Accessibility, `CGPreflightListenEventAccess()` for Input Monitoring, and
AVFoundation's authorization status for the microphone. Prints exactly which
System Settings pane to fix if any check fails.

## Setup from scratch (one time, ~10 minutes)

Prerequisites: an Apple Silicon Mac, Python 3.11+, and [Ollama](https://ollama.com/download) installed.

```sh
cd ~/prastav.ai

# 1. Python environment + libraries
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 2. Download the Whisper model into the local cache (needs internet, once)
.venv/bin/python -c "from huggingface_hub import snapshot_download; snapshot_download('mlx-community/whisper-base-mlx')"

# 3. Download the cleanup model (needs internet, once)
ollama pull llama3.2:3b
```

Then grant permissions: System Settings → Privacy & Security → enable your
terminal app under **Accessibility** and **Input Monitoring** (Microphone is
prompted automatically on first recording). Quit and reopen the terminal.

Run it:

```sh
.venv/bin/python -m dictate
```

## Tests

Pure-logic tests (config validation, cleanup caging and fallback) run
offline with no models, mic, or Ollama needed:

```sh
.venv/bin/pip install pytest
.venv/bin/python -m pytest tests/
```

## Configuration (`config.json`)

| Key | Default | What it does |
|---|---|---|
| `whisper_model` | `"base"` | Speech model. `"small"` = more accurate, a bit slower. `"large-v3-turbo"` = best, needs the most memory. |
| `cleanup_model` | `"llama3.2:3b"` | Ollama model for cleanup. Alternatives: `"phi3:mini"`, `"qwen2.5:7b-instruct-q4_0"` (pull them with `ollama pull` first). |
| `hotkey` | `"alt_r"` | Push-to-talk key (right Option). Any `pynput` key name or a single character. |
| `injection` | `"clipboard"` | `"clipboard"` = paste via Cmd+V. `"unicode"` = type characters directly. |
| `min_words_for_cleanup` | `8` | Transcripts shorter than this skip the LLM for speed. |
| `ollama_keep_alive` | `"2m"` | How long Ollama keeps the LLM in memory after use. |
| `restore_clipboard` | `true` | Put your old clipboard contents back after pasting. |

Edit the file, then restart the app for changes to take effect.
