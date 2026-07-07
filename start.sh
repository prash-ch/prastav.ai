#!/usr/bin/env bash
# Start the dictation tool in the background from the project venv.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "No .venv found — see README.md for setup." >&2
  exit 1
fi

if [ -f run.pid ] && kill -0 "$(cat run.pid)" 2>/dev/null; then
  echo "Already running (pid $(cat run.pid)). Use ./stop.sh first."
  exit 1
fi

: > dictate.log
nohup ./.venv/bin/python -m dictate >> dictate.log 2>&1 &
PID=$!
echo "$PID" > run.pid

# Model loading takes a while; wait for the ready line, and catch an early
# death (e.g. missing microphone/accessibility permissions) instead of
# reporting a start that didn't happen.
for _ in $(seq 1 120); do
  if ! kill -0 "$PID" 2>/dev/null; then
    echo "Failed to start — last log lines:" >&2
    tail -5 dictate.log >&2
    rm -f run.pid
    exit 1
  fi
  if grep -q "^Ready\." dictate.log 2>/dev/null; then
    echo "dictate started (pid $PID, logs in dictate.log):"
    grep "^Ready\." dictate.log
    exit 0
  fi
  sleep 1
done
echo "Started (pid $PID) but no 'Ready.' after 120s — check: tail -f dictate.log" >&2
