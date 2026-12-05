#!/bin/sh
# Build the current release and native installer on this machine.
# macOS: double-click BUILD-INSTALLER.command or run this script.
# Linux: sh scripts/build-installer.sh

set -eu
cd "$(dirname "$0")/.."

find_python() {
    for candidate in "${PYTHON:-}" python3.13 python3.12 python3.11 python3; do
        [ -n "$candidate" ] || continue
        if command -v "$candidate" >/dev/null 2>&1; then
            if "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
                printf '%s\n' "$candidate"
                return 0
            fi
        fi
    done
    return 1
}

PYTHON_BIN="$(find_python || true)"
if [ -z "$PYTHON_BIN" ]; then
    cat >&2 <<'EOF'
Python 3.11+ is required (3.12 recommended).

macOS: install Python 3.12 from https://www.python.org/downloads/
       or run: brew install python@3.12
Linux: install python3.11/python3.12 and python3-venv from your package manager.
EOF
    exit 1
fi

printf 'Using %s\n' "$("$PYTHON_BIN" --version)"
"$PYTHON_BIN" -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements-dev.txt -r requirements-launcher.txt
exec .venv/bin/python tools/build_local_release.py "$@"
