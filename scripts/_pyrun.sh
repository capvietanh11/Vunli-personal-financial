#!/usr/bin/env bash
# Cross-platform Python launcher for AI log hooks.
# Prefers the project's own .venv — it's guaranteed to have python-dotenv
# (see requirements.txt) so submit_log.py can actually read AI_LOG_SERVER /
# AI_LOG_API_KEY from .env. A bare system Python picked up from PATH may lack
# python-dotenv, in which case load_dotenv() silently no-ops and submission
# is skipped with no visible error during `git push`.
# Falls back to python3 → python → py -3 on PATH; on Windows, falls back to
# common Python install locations because Git Bash launched by some hooks
# gets a stripped PATH that omits the Windows Python directory.
# Designed to be sourced or called as: bash scripts/_pyrun.sh <script> [args...]
#
# Exits 0 silently if no Python is found — hooks must never block the AI tool.
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" >/dev/null 2>&1 && pwd)"
for cand in "$SCRIPT_DIR/../.venv/Scripts/python.exe" "$SCRIPT_DIR/../.venv/bin/python"; do
  if [ -x "$cand" ]; then
    exec "$cand" "$@"
  fi
done

if command -v python3 >/dev/null 2>&1; then
  PY=python3
elif command -v python >/dev/null 2>&1; then
  PY=python
elif command -v py >/dev/null 2>&1; then
  PY="py -3"
else
  # PATH lookup failed — probe standard Windows install locations.
  PY=""
  shopt -s nullglob 2>/dev/null || true
  for cand in \
    /c/Users/*/AppData/Local/Programs/Python/Python*/python.exe \
    "/c/Program Files/Python"*/python.exe \
    "/c/Program Files (x86)/Python"*/python.exe \
    /c/Python*/python.exe; do
    if [ -x "$cand" ]; then PY="$cand"; break; fi
  done
  shopt -u nullglob 2>/dev/null || true
  [ -n "$PY" ] || exit 0
fi

# shellcheck disable=SC2086
exec $PY "$@"
