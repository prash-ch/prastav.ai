"""Startup permission checks — fail loudly, never silently.

macOS gates three capabilities this app needs:
  - Microphone           (record speech)
  - Input Monitoring     (pynput global hotkey listener)
  - Accessibility        (synthetic keystrokes: Cmd+V / unicode typing)

The grants attach to the host process (Terminal / iTerm2), not the venv python.
"""

import sys


def check_permissions() -> list[str]:
    """Return a list of human-readable problems; empty list means all good."""
    problems = []

    # Accessibility (needed to post synthetic key events)
    try:
        from ApplicationServices import AXIsProcessTrusted

        if not AXIsProcessTrusted():
            problems.append(
                "Accessibility: NOT granted. System Settings > Privacy & Security > "
                "Accessibility — add and enable your terminal app."
            )
    except ImportError:
        problems.append("Accessibility: cannot check (pyobjc ApplicationServices missing).")

    # Input Monitoring (needed for the global hotkey listener)
    try:
        from Quartz import CGPreflightListenEventAccess

        if not CGPreflightListenEventAccess():
            problems.append(
                "Input Monitoring: NOT granted. System Settings > Privacy & Security > "
                "Input Monitoring — add and enable your terminal app."
            )
    except ImportError:
        problems.append("Input Monitoring: cannot check (pyobjc Quartz missing).")

    # Microphone
    try:
        from AVFoundation import AVCaptureDevice, AVMediaTypeAudio

        status = AVCaptureDevice.authorizationStatusForMediaType_(AVMediaTypeAudio)
        # 0 = notDetermined (macOS will prompt on first record), 3 = authorized
        if status not in (0, 3):
            problems.append(
                "Microphone: DENIED. System Settings > Privacy & Security > "
                "Microphone — enable your terminal app."
            )
    except ImportError:
        # Non-fatal: sounddevice will still trigger the OS prompt on first use.
        pass

    return problems


def require_permissions() -> None:
    problems = check_permissions()
    if problems:
        print("Missing macOS permissions — fix these and restart:", file=sys.stderr)
        for p in problems:
            print(f"  • {p}", file=sys.stderr)
        print(
            "\nNote: grant the permissions to the TERMINAL app you launch this from, "
            "then fully quit and reopen it.",
            file=sys.stderr,
        )
        raise SystemExit(1)
