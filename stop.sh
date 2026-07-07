#!/usr/bin/env bash
# Stop the dictation tool and make sure nothing is left running.
set -euo pipefail
cd "$(dirname "$0")"

stop_pid() {
  local pid="$1"
  kill -TERM "$pid" 2>/dev/null || true
  # SIGTERM exits through the app's graceful Ctrl+C path; give it 10s
  for _ in $(seq 1 20); do
    kill -0 "$pid" 2>/dev/null || return 0
    sleep 0.5
  done
  echo "Process $pid did not exit; sending SIGKILL."
  kill -KILL "$pid" 2>/dev/null || true
}

if [ -f run.pid ]; then
  PID="$(cat run.pid)"
  if kill -0 "$PID" 2>/dev/null; then
    stop_pid "$PID"
    echo "Stopped dictate (pid $PID)."
  else
    echo "Process $PID not running; cleaning up pid file."
  fi
  rm -f run.pid
else
  echo "No run.pid file."
fi

# safety net: catch instances started by hand (note -i: the process runs as
# capital-P "Python" on macOS, so the match must be case-insensitive)
if pgrep -qif "python -m dictate" 2>/dev/null; then
  echo "Killing stray dictate process(es)..."
  pkill -TERM -if "python -m dictate" || true
  sleep 1
  pkill -KILL -if "python -m dictate" 2>/dev/null || true
fi

if pgrep -qif "python -m dictate" 2>/dev/null; then
  echo "WARNING: a dictate process is still alive:"
  pgrep -ifl "python -m dictate"
  exit 1
fi
echo "No dictate processes remain."
