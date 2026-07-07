# Using the Dictation Tool — Start, Stop, and Everyday Use

## Starting it

```sh
cd ~/prastav.ai
./start.sh
```

The script launches the tool **in the background** (your terminal prompt comes
right back — nothing stays running in the tab, so Ctrl+C afterwards can't hurt
it), waits for the models to load, and prints the ready line:

```
dictate started (pid …, logs in dictate.log):
Ready. Hold [alt_r] to dictate; release to insert at cursor.
```

If startup fails (e.g. a permissions problem), the script says so and shows
the last log lines instead of pretending it started. It also refuses to start
a second copy if one is already running.

The dictation log (what was heard, what was inserted, how long each step
took) lives in `dictate.log` — watch it live with `tail -f dictate.log`.

## Stopping it

```sh
cd ~/prastav.ai
./stop.sh
```

This shuts the tool down gracefully (the same clean exit path as Ctrl+C),
escalates to a force-kill only if it doesn't exit within 10 seconds, also
catches any copy that was started by hand with `nohup` or in a tab, and then
**verifies** nothing is left before printing `No dictate processes remain.`

To check for yourself at any time:

```sh
pgrep -ifl "python -m dictate"   # no output = nothing running
```

(The `-i` matters: on macOS the process actually runs with a capital-P
`Python`, so a case-sensitive match would miss it.)

### Running it in the foreground instead (optional)

If you prefer a dedicated tab with live output, the old way still works —
`.venv/bin/python -m dictate`, then Ctrl+C in that tab to quit. `./stop.sh`
will also find and stop a copy started this way.

## Dictating into Claude Code

1. Click into the Claude Code prompt line (where you normally type).
2. **Press and hold the RIGHT Option (⌥) key** — the one to the right of the space bar.
3. Speak naturally. Don't worry about "um"s — they get cleaned out.
4. **Release** the key. In ~1–3 seconds the cleaned text appears at your cursor.
5. Press Enter to send it to Claude, exactly as if you had typed it.

## Dictating into Mail (or any other app)

Nothing needs to change — the tool types into **whatever app has keyboard
focus**. For an email:

1. Open Mail and start a new message.
2. Click into the **body** of the email (or the subject line — wherever you
   want text to land, the cursor position is the target).
3. Hold right Option, speak a sentence or two, release.
4. The cleaned text appears at the cursor. Repeat per paragraph.

Tips for email and longer writing:

- Dictate **one or two sentences at a time**, not whole paragraphs — shorter
  chunks transcribe faster and are easier to fix if a word comes out wrong.
- Say punctuation words if you want specific marks ("comma", "new paragraph"
  won't be interpreted as commands — this tool keeps it simple — but the
  cleanup model adds normal sentence punctuation automatically).
- The same works in Notes, Slack, browser text boxes, Word — anywhere a
  cursor blinks.

## Starting automatically at login (optional)

macOS runs per-user startup programs via **launchd**. One file tells it what
to run; then the tool starts silently every time you log in — no Terminal
window needed.

### 1. Create the launch agent file

Copy-paste this whole block into a Terminal:

```sh
mkdir -p ~/Library/LaunchAgents
cat > ~/Library/LaunchAgents/com.local.dictate.plist <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
 "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.local.dictate</string>
    <key>ProgramArguments</key>
    <array>
        <string>$HOME/prastav.ai/.venv/bin/python</string>
        <string>-m</string>
        <string>dictate</string>
    </array>
    <key>WorkingDirectory</key>
    <string>$HOME/prastav.ai</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/tmp/dictate.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/dictate.log</string>
</dict>
</plist>
EOF
```

(`KeepAlive` means macOS restarts it automatically if it ever crashes.)

### 2. Grant permissions to Python itself

When launchd starts the tool, there is no Terminal involved — so the
permissions must be granted to the **Python binary** instead:

System Settings → Privacy & Security → **Accessibility**, **Input
Monitoring**, and **Microphone** → click **+** → press **Cmd+Shift+G** and
paste:

```
$HOME/prastav.ai/.venv/bin/python
```

(If the picker won't accept that path, use Cmd+Shift+G with
`/Library/Frameworks/Python.framework/Versions/3.13/Resources/Python.app`
instead — that's the real app bundle behind the venv.)

### 3. Turn it on

```sh
launchctl load ~/Library/LaunchAgents/com.local.dictate.plist
```

That starts it right now **and** registers it for every future login.
Check it's alive: `tail /tmp/dictate.log` should show the `Ready.` line.

### Managing it afterwards

| What | Command |
|---|---|
| Stop until next login | `launchctl unload ~/Library/LaunchAgents/com.local.dictate.plist` |
| Start again / re-enable | `launchctl load ~/Library/LaunchAgents/com.local.dictate.plist` |
| Remove from startup permanently | `launchctl unload ~/Library/LaunchAgents/com.local.dictate.plist && rm ~/Library/LaunchAgents/com.local.dictate.plist` |
| See its log | `tail -f /tmp/dictate.log` |

Note: while the launch agent is loaded, don't also start the tool manually —
two copies would both react to the hotkey and paste everything twice.

## If something doesn't work

| Symptom | Fix |
|---|---|
| Holding the key does nothing | The tool isn't running — start it (see above). |
| `Missing macOS permissions` error at startup | System Settings → Privacy & Security → enable **Terminal** under **Accessibility** and **Input Monitoring**, then fully quit and reopen Terminal. |
| Records but inserts nothing | Check the log tab — if it says `(no speech detected)` speak louder/closer; first-ever run also pops a **Microphone** permission dialog you must Allow. |
| Text pastes into the wrong app | Whatever app you clicked last gets the text — click into your target field before holding the key. |
| Cleanup feels slow | First dictation after a pause reloads the Ollama model (~2s extra). Subsequent ones are faster. Short phrases (under 8 words) skip cleanup entirely. |
| Want better accuracy | Edit `config.json`: change `"whisper_model": "base"` to `"small"`. Restart the tool. |

## Known issue: "I stopped it, but the hotkey still works"

This actually happened during testing. `pkill -f "python -m dictate"`
(lowercase, no `-i`) reports success but **only kills the shell wrapper** —
the real process keeps running and keeps responding to the hotkey.

Why: the venv's `python` on macOS is a link into the Python framework, so
the process actually runs as capital-P
`…/Python.app/Contents/MacOS/Python -m dictate`, which a case-sensitive
pattern never matches.

How to be sure it's really stopped:

```sh
# kill it case-insensitively
pkill -if "python -m dictate"

# verify NOTHING comes back from this (case-insensitive search):
ps aux | grep -i "[d]ictate"
```

If `ps` still shows a line, kill that PID directly: `kill <PID>`. The final
test is the hotkey itself — hold it and speak; nothing should be inserted.
