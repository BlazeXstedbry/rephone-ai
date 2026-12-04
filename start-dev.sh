#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_PYTHON="$BACKEND_DIR/.venv/bin/python"
VENV_UVICORN="$BACKEND_DIR/.venv/bin/uvicorn"

if [ ! -x "$VENV_UVICORN" ]; then
  echo "ERROR: Backend virtual environment not found at $BACKEND_DIR/.venv"
  echo "Run: cd backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && python scripts/train_all.py"
  exit 1
fi

check_port() {
  local port="$1"
  if lsof -iTCP:"$port" -sTCP:LISTEN -t >/dev/null 2>&1; then
    echo "WARNING: Port $port is already in use (PID: $(lsof -iTCP:"$port" -sTCP:LISTEN -t | tr '\n' ' '))."
    return 1
  fi
  return 0
}

PIDS=()
cleanup() {
  echo ""
  echo "Shutting down RePhone AI services..."
  for pid in "${PIDS[@]:-}"; do
    kill "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT INT TERM

BACKEND_PORT="${REPHONE_API_PORT:-8000}"
FRONTEND_PORT="${REPHONE_FRONTEND_PORT:-4174}"

if check_port "$BACKEND_PORT"; then
  echo "Starting FastAPI backend on http://127.0.0.1:${BACKEND_PORT} (docs: http://127.0.0.1:${BACKEND_PORT}/docs)..."
  (cd "$BACKEND_DIR" && "$VENV_UVICORN" app.main:app --reload --host 127.0.0.1 --port "$BACKEND_PORT") &
  PIDS+=($!)
fi

if check_port "$FRONTEND_PORT"; then
  echo "Starting static frontend server on http://localhost:${FRONTEND_PORT}/..."
  python3 -m http.server "$FRONTEND_PORT" --directory "$FRONTEND_DIR" &
  PIDS+=($!)
fi

if [ "${#PIDS[@]}" -eq 0 ]; then
  echo "Both port ${BACKEND_PORT} and port ${FRONTEND_PORT} are already running."
  exit 0
fi

wait
