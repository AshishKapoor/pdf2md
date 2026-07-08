#!/usr/bin/env bash
#
# pdf2md helper script.
#
#   ./setup.sh setup    Install backend (venv + pip) and frontend (npm) deps.
#   ./setup.sh start     Start backend (:8000) and frontend (:5173) together.
#   ./setup.sh clean     Remove generated output, uploads, and caches.
#   ./setup.sh help      Show this message.
#
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_DIR="$BACKEND_DIR/.venv"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"

# --- pretty output ---------------------------------------------------------
c_reset=$'\033[0m'; c_blue=$'\033[34m'; c_green=$'\033[32m'
c_yellow=$'\033[33m'; c_red=$'\033[31m'
info()  { printf "%s==>%s %s\n" "$c_blue"   "$c_reset" "$*"; }
ok()    { printf "%s  ✓%s %s\n" "$c_green"  "$c_reset" "$*"; }
warn()  { printf "%s  !%s %s\n" "$c_yellow" "$c_reset" "$*"; }
err()   { printf "%s  ✗%s %s\n" "$c_red"    "$c_reset" "$*" >&2; }

require() {
  if ! command -v "$1" >/dev/null 2>&1; then
    err "'$1' is required but not found on PATH. $2"
    exit 1
  fi
}

# --- commands --------------------------------------------------------------
cmd_setup() {
  require python3 "Install Python 3.10+."
  require npm     "Install Node 18+ (which bundles npm)."
  if ! command -v ocrmypdf >/dev/null 2>&1; then
    warn "ocrmypdf not found. Install it with: brew install ocrmypdf tesseract"
  fi

  info "Creating Python virtualenv"
  [ -d "$VENV_DIR" ] || python3 -m venv "$VENV_DIR"
  ok "venv ready at backend/.venv"

  info "Installing backend dependencies"
  "$VENV_DIR/bin/pip" install --quiet --upgrade pip
  "$VENV_DIR/bin/pip" install --quiet -r "$BACKEND_DIR/requirements.txt"
  ok "backend dependencies installed"

  info "Installing frontend dependencies"
  ( cd "$FRONTEND_DIR" && npm install --silent )
  ok "frontend dependencies installed"

  ok "Setup complete. Run './setup.sh start' next."
}

cmd_start() {
  # Auto-run setup if the environment isn't ready yet.
  if [ ! -x "$VENV_DIR/bin/uvicorn" ] || [ ! -d "$FRONTEND_DIR/node_modules" ]; then
    warn "Dependencies missing; running setup first."
    cmd_setup
  fi

  local backend_pid="" frontend_pid=""
  cleanup() {
    info "Shutting down..."
    [ -n "$backend_pid" ]  && kill "$backend_pid"  2>/dev/null || true
    [ -n "$frontend_pid" ] && kill "$frontend_pid" 2>/dev/null || true
    wait 2>/dev/null || true
    ok "Stopped."
  }
  trap cleanup INT TERM EXIT

  info "Starting backend on http://localhost:$BACKEND_PORT"
  ( cd "$BACKEND_DIR" && exec "$VENV_DIR/bin/uvicorn" app.main:app --port "$BACKEND_PORT" ) &
  backend_pid=$!

  info "Starting frontend on http://localhost:$FRONTEND_PORT"
  ( cd "$FRONTEND_DIR" && exec npm run dev -- --port "$FRONTEND_PORT" ) &
  frontend_pid=$!

  ok "Both servers running. Open http://localhost:$FRONTEND_PORT  (Ctrl+C to stop)"
  wait
}

cmd_clean() {
  info "Removing generated output and uploads"
  rm -rf "$ROOT_DIR/output/.work" "$ROOT_DIR/output/.uploads"
  find "$ROOT_DIR/output" -maxdepth 1 -type f \( -name '*.md' -o -name '*.pdf' \) -delete 2>/dev/null || true
  ok "output/ cleared"

  info "Removing Python caches"
  find "$BACKEND_DIR" -type d -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true
  ok "caches cleared"

  if [ "${1:-}" = "--all" ]; then
    warn "Removing installed dependencies (venv, node_modules, dist)"
    rm -rf "$VENV_DIR" "$FRONTEND_DIR/node_modules" "$FRONTEND_DIR/dist"
    ok "dependencies removed (run './setup.sh setup' to reinstall)"
  else
    info "Tip: use './setup.sh clean --all' to also remove venv and node_modules."
  fi
}

cmd_help() {
  sed -n '3,8p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

# --- dispatch --------------------------------------------------------------
case "${1:-help}" in
  setup) cmd_setup ;;
  start) cmd_start ;;
  clean) shift; cmd_clean "${1:-}" ;;
  help|-h|--help) cmd_help ;;
  *) err "Unknown command: $1"; echo; cmd_help; exit 1 ;;
esac
