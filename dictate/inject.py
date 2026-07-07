"""Insert text at the cursor of the focused app.

Primary path: clipboard + simulated Cmd+V (terminals handle paste most reliably).
Fallback/alternative (config `injection: "unicode"`): CGEventPost keyboard events
carrying unicode payloads — types directly without touching the clipboard.
"""

import time

import pyperclip
from pynput.keyboard import Controller, Key

_keyboard = Controller()


def inject_clipboard(text: str, restore: bool = True) -> None:
    previous = None
    if restore:
        try:
            previous = pyperclip.paste()
        except pyperclip.PyperclipException:
            previous = None
    pyperclip.copy(text)
    time.sleep(0.08)  # let the pasteboard settle before the paste keystroke
    with _keyboard.pressed(Key.cmd):
        _keyboard.press("v")
        _keyboard.release("v")
    if restore and previous is not None:
        time.sleep(0.35)  # don't clobber the clipboard before the paste lands
        pyperclip.copy(previous)


def inject_unicode(text: str) -> None:
    from Quartz import (
        CGEventCreateKeyboardEvent,
        CGEventKeyboardSetUnicodeString,
        CGEventPost,
        kCGHIDEventTap,
    )

    # CGEventKeyboardSetUnicodeString caps out around 20 UTF-16 units per event.
    for i in range(0, len(text), 16):
        chunk = text[i : i + 16]
        down = CGEventCreateKeyboardEvent(None, 0, True)
        CGEventKeyboardSetUnicodeString(down, len(chunk), chunk)
        CGEventPost(kCGHIDEventTap, down)
        up = CGEventCreateKeyboardEvent(None, 0, False)
        CGEventKeyboardSetUnicodeString(up, len(chunk), chunk)
        CGEventPost(kCGHIDEventTap, up)
        time.sleep(0.005)


def inject(text: str, method: str, restore_clipboard: bool = True) -> None:
    if method == "unicode":
        inject_unicode(text)
    else:
        try:
            inject_clipboard(text, restore=restore_clipboard)
        except pyperclip.PyperclipException:
            inject_unicode(text)
