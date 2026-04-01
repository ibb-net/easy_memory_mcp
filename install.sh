#!/usr/bin/env bash
# install.sh — One-click install and register easy_memory_mcp
#
# Usage:
#   bash install.sh                        # install with default settings
#   MEMORY_PATH=/data/memory bash install.sh
#   MEMORY_MCP_NAMESPACE=myagent bash install.sh
#
# What it does:
#   1. Installs the Python package (pip install)
#   2. Creates the storage directory
#   3. Patches ~/.claude/claude_desktop_config.json to register the MCP server
#
# Environment variables:
#   MEMORY_PATH          Storage directory (default: ~/memory-mcp)
#   MEMORY_MCP_NAMESPACE Default namespace  (default: default)
#   PYTHON               Python executable  (default: python3)

set -euo pipefail

# ── Config ────────────────────────────────────────────────────────────────────
PYTHON="${PYTHON:-python3}"
MEMORY_PATH="${MEMORY_PATH:-$HOME/memory-mcp}"
MEMORY_MCP_NAMESPACE="${MEMORY_MCP_NAMESPACE:-default}"
CLAUDE_CONFIG="$HOME/.claude/claude_desktop_config.json"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ── Helpers ───────────────────────────────────────────────────────────────────
info()  { echo "[INFO]  $*"; }
ok()    { echo "[OK]    $*"; }
warn()  { echo "[WARN]  $*"; }
error() { echo "[ERROR] $*" >&2; exit 1; }

# ── 1. Check Python version ───────────────────────────────────────────────────
info "Checking Python version..."
PY_VERSION=$("$PYTHON" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
PY_MAJOR=$(echo "$PY_VERSION" | cut -d. -f1)
PY_MINOR=$(echo "$PY_VERSION" | cut -d. -f2)
if [[ "$PY_MAJOR" -lt 3 || ( "$PY_MAJOR" -eq 3 && "$PY_MINOR" -lt 11 ) ]]; then
    error "Python 3.11+ required, found $PY_VERSION"
fi
ok "Python $PY_VERSION"

# ── 2. Install the package ────────────────────────────────────────────────────
info "Installing easy-memory-mcp..."

# Detect whether pip needs --break-system-packages (PEP 668 externally-managed env)
PIP_EXTRA_ARGS=()
STDLIB_PATH=$("$PYTHON" -c "import sysconfig; print(sysconfig.get_path('stdlib'))")
if [[ -f "${STDLIB_PATH}/EXTERNALLY-MANAGED" ]]; then
    PIP_EXTRA_ARGS=(--break-system-packages)
    info "Detected externally-managed environment; using --break-system-packages"
fi

if [[ -f "$SCRIPT_DIR/pyproject.toml" ]]; then
    # Running from source repo — install in editable mode
    "$PYTHON" -m pip install -e "$SCRIPT_DIR" --quiet "${PIP_EXTRA_ARGS[@]}"
    info "Installed from source (editable)"
else
    "$PYTHON" -m pip install easy-memory-mcp --quiet "${PIP_EXTRA_ARGS[@]}"
fi
ok "Package installed"

# ── 3. Create storage directory ───────────────────────────────────────────────
info "Creating storage directory: $MEMORY_PATH"
mkdir -p "$MEMORY_PATH"
ok "Storage directory ready"

# ── 4. Register with Claude Code ─────────────────────────────────────────────
PYTHON_BIN=$("$PYTHON" -c "import sys; print(sys.executable)")

if command -v python3 &>/dev/null; then
    :
fi

# Determine config path
CONFIG_DIR="$(dirname "$CLAUDE_CONFIG")"
mkdir -p "$CONFIG_DIR"

if [[ -f "$CLAUDE_CONFIG" ]]; then
    # Back up existing config
    cp "$CLAUDE_CONFIG" "${CLAUDE_CONFIG}.bak"
    info "Backed up existing config to ${CLAUDE_CONFIG}.bak"

    # Check if 'memory' key already exists
    if "$PYTHON" -c "
import json, sys
with open('$CLAUDE_CONFIG') as f:
    cfg = json.load(f)
sys.exit(0 if 'memory' in cfg.get('mcpServers', {}) else 1)
" 2>/dev/null; then
        warn "'memory' MCP already registered in $CLAUDE_CONFIG — skipping patch"
        warn "To re-register, remove the 'memory' key and re-run this script"
    else
        # Inject the memory server entry
        "$PYTHON" - <<PYEOF
import json

with open('$CLAUDE_CONFIG') as f:
    cfg = json.load(f)

cfg.setdefault('mcpServers', {})['memory'] = {
    'command': '$PYTHON_BIN',
    'args': ['-m', 'easy_memory_mcp'],
    'env': {
        'MEMORY_MCP_PATH': '$MEMORY_PATH',
        'MEMORY_MCP_NAMESPACE': '$MEMORY_MCP_NAMESPACE',
    }
}

with open('$CLAUDE_CONFIG', 'w') as f:
    json.dump(cfg, f, indent=2)
    f.write('\n')

print('[OK]    Registered memory MCP in $CLAUDE_CONFIG')
PYEOF
    fi
else
    # Create a fresh config
    "$PYTHON" - <<PYEOF
import json

cfg = {
    'mcpServers': {
        'memory': {
            'command': '$PYTHON_BIN',
            'args': ['-m', 'easy_memory_mcp'],
            'env': {
                'MEMORY_MCP_PATH': '$MEMORY_PATH',
                'MEMORY_MCP_NAMESPACE': '$MEMORY_MCP_NAMESPACE',
            }
        }
    }
}

with open('$CLAUDE_CONFIG', 'w') as f:
    json.dump(cfg, f, indent=2)
    f.write('\n')

print('[OK]    Created $CLAUDE_CONFIG')
PYEOF
fi

# ── 5. Verify ─────────────────────────────────────────────────────────────────
info "Verifying installation..."
"$PYTHON" -c "import easy_memory_mcp; print(f'[OK]    easy_memory_mcp {easy_memory_mcp.__version__} importable')"

echo ""
echo "════════════════════════════════════════════"
echo "  easy_memory_mcp installed successfully"
echo "  Storage : $MEMORY_PATH"
echo "  Namespace: $MEMORY_MCP_NAMESPACE"
echo "  Restart Claude Code to activate the MCP."
echo "════════════════════════════════════════════"
