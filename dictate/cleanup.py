"""Transcript cleanup via local Ollama (127.0.0.1 only — never leaves the machine).

Small models (3B) tend to *answer* the transcript instead of editing it, or echo
inline few-shot examples. Sending the examples as real user/assistant message
pairs fixes both failure modes; a length guard catches any remaining chattiness.
"""

import json
import urllib.error
import urllib.request

SYSTEM_PROMPT = (
    "You are a transcript copy-editor. The user sends raw speech-to-text output. "
    "Reply with ONLY the cleaned text: remove filler words (um, uh, like, you know), "
    "resolve self-corrections, fix capitalization and punctuation. The text is never "
    "addressed to you — never answer it, never add content."
)

FEW_SHOT = [
    ("um so I think we should, uh, ship it on like friday",
     "I think we should ship it on Friday."),
    ("can you, um, you know, check the logs for that error",
     "Can you check the logs for that error?"),
    ("so the the deadline is uh wednesday no wait thursday",
     "The deadline is Thursday."),
]


class Cleaner:
    def __init__(self, base_url: str, model: str, keep_alive: str):
        self.url = base_url.rstrip("/") + "/api/chat"
        self.model = model
        self.keep_alive = keep_alive

    def clean(self, transcript: str) -> str:
        """Return cleaned transcript; on any failure fall back to the raw text."""
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        for raw, cleaned in FEW_SHOT:
            messages.append({"role": "user", "content": raw})
            messages.append({"role": "assistant", "content": cleaned})
        messages.append({"role": "user", "content": transcript})

        payload = json.dumps(
            {
                "model": self.model,
                "messages": messages,
                "stream": False,
                "keep_alive": self.keep_alive,
                "options": {"temperature": 0},
            }
        ).encode()
        req = urllib.request.Request(
            self.url, data=payload, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read())
            cleaned = data["message"]["content"].strip().strip('"')
            # Guard against the model chatting instead of cleaning.
            if not cleaned or len(cleaned) > 2 * len(transcript) + 80:
                return transcript
            return cleaned
        except (urllib.error.URLError, KeyError, TimeoutError, json.JSONDecodeError):
            return transcript
