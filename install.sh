#!/usr/bin/env bash
# install.sh — Interactive installer for easy_memory_mcp
#
# Usage:
#   bash install.sh              # interactive menu
#   bash install.sh --install    # non-interactive install
#   bash install.sh --uninstall  # non-interactive uninstall
#   bash install.sh --status     # show status
#
# Environment overrides:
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
PORT="${PORT:-8135}"
SERVICE_NAME="easy-memory-mcp"
SERVICE_FILE="$HOME/.config/systemd/user/${SERVICE_NAME}.service"
LOG_FILE="$HOME/memory-mcp/server.log"

# ── Colors ────────────────────────────────────────────────────────────────────
if [[ -t 1 ]]; then
    RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
    BLUE='\033[0;34m'; CYAN='\033[0;36m'; BOLD='\033[1m'; RESET='\033[0m'
else
    RED=''; GREEN=''; YELLOW=''; BLUE=''; CYAN=''; BOLD=''; RESET=''
fi

# ── Helpers ───────────────────────────────────────────────────────────────────
info()    { echo -e "${CYAN}[INFO]${RESET}  $*"; }
ok()      { echo -e "${GREEN}[OK]${RESET}    $*"; }
warn()    { echo -e "${YELLOW}[WARN]${RESET}  $*"; }
error()   { echo -e "${RED}[ERROR]${RESET} $*" >&2; exit 1; }
header()  { echo -e "\n${BOLD}${BLUE}══ $* ══${RESET}"; }
prompt()  { echo -e "${YELLOW}$*${RESET}"; }

# ── Python check ──────────────────────────────────────────────────────────────
check_python() {
    PY_VERSION=$("$PYTHON" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>/dev/null) \
        || error "Python not found: $PYTHON"
    PY_MAJOR=$(echo "$PY_VERSION" | cut -d. -f1)
    PY_MINOR=$(echo "$PY_VERSION" | cut -d. -f2)
    if [[ "$PY_MAJOR" -lt 3 || ( "$PY_MAJOR" -eq 3 && "$PY_MINOR" -lt 11 ) ]]; then
        error "Python 3.11+ required, found $PY_VERSION"
    fi
    PYTHON_BIN=$("$PYTHON" -c "import sys; print(sys.executable)")
}

# ── pip flags ─────────────────────────────────────────────────────────────────
get_pip_flags() {
    PIP_EXTRA_ARGS=()
    STDLIB_PATH=$("$PYTHON" -c "import sysconfig; print(sysconfig.get_path('stdlib'))")
    if [[ -f "${STDLIB_PATH}/EXTERNALLY-MANAGED" ]]; then
        PIP_EXTRA_ARGS=(--break-system-packages)
    fi
}

# ── Install package ───────────────────────────────────────────────────────────
do_install_package() {
    header "Installing Python Package"
    check_python
    ok "Python $PY_VERSION at $PYTHON_BIN"
    get_pip_flags
    if [[ -f "$SCRIPT_DIR/pyproject.toml" ]]; then
        "$PYTHON" -m pip install -e "$SCRIPT_DIR" --quiet "${PIP_EXTRA_ARGS[@]}"
        ok "Installed from source (editable)"
    else
        "$PYTHON" -m pip install easy-memory-mcp --quiet "${PIP_EXTRA_ARGS[@]}"
        ok "Installed from PyPI"
    fi
    mkdir -p "$MEMORY_PATH"
    ok "Storage directory: $MEMORY_PATH"
}

# ── Register Claude Code MCP ──────────────────────────────────────────────────
do_register_claude() {
    header "Registering Claude Code MCP"

    if ! command -v claude &>/dev/null; then
        warn "claude CLI not found — skipping MCP registration"
        return
    fi

    # Remove existing entry if present (ignore errors)
    claude mcp remove memory -s user 2>/dev/null || true

    claude mcp add memory -s user --transport sse "http://localhost:${PORT}/sse"
    ok "Registered memory MCP via SSE: http://localhost:${PORT}/sse"
}

# ── Create systemd user service ───────────────────────────────────────────────
do_install_service() {
    header "Installing systemd User Service"
    check_python
    get_pip_flags

    if ! command -v systemctl &>/dev/null; then
        warn "systemctl not found — skipping service installation"
        return
    fi

    mkdir -p "$(dirname "$SERVICE_FILE")"
    mkdir -p "$MEMORY_PATH"

    cat > "$SERVICE_FILE" <<EOF
[Unit]
Description=easy-memory-mcp HTTP server
After=network.target

[Service]
Type=simple
ExecStart=$PYTHON_BIN -m easy_memory_mcp --transport sse --port $PORT
Environment=MEMORY_MCP_PATH=$MEMORY_PATH
Environment=MEMORY_MCP_NAMESPACE=$MEMORY_MCP_NAMESPACE
Restart=on-failure
RestartSec=5
StandardOutput=append:$LOG_FILE
StandardError=append:$LOG_FILE

[Install]
WantedBy=default.target
EOF

    systemctl --user daemon-reload
    systemctl --user enable "$SERVICE_NAME"
    ok "Service installed: $SERVICE_FILE"
    ok "Service enabled for user session"
}

# ── Download embedding model ─────────────────────────────────────────────────
do_download_model() {
    header "Download Embedding Model"
    check_python

    # Read current model from env or default
    local model="${MEMORY_MCP_EMBEDDING_MODEL:-BAAI/bge-m3}"

    echo -e "  Available models:"
    echo -e "  ${CYAN}1)${RESET} BAAI/bge-m3          (recommended, multilingual, ~2GB)"
    echo -e "  ${CYAN}2)${RESET} all-MiniLM-L6-v2     (lightweight, English only, ~90MB)"
    echo -e "  ${CYAN}3)${RESET} Custom model name"
    echo ""
    prompt "Select model [default: $model]: "
    read -r model_choice

    case "$model_choice" in
        1|"") model="BAAI/bge-m3" ;;
        2)    model="all-MiniLM-L6-v2" ;;
        3)
            prompt "Enter HuggingFace model name: "
            read -r model
            [[ -z "$model" ]] && error "Model name cannot be empty"
            ;;
        *)    model="$model_choice" ;;
    esac

    info "Model: $model"

    # Check if already cached
    local cached=false
    if "$PYTHON" -c "
from sentence_transformers import SentenceTransformer
import os
cache_dir = os.path.expanduser('~/.cache/torch/sentence_transformers')
model_dir = os.path.join(cache_dir, '${model}'.replace('/', '_'))
if os.path.isdir(model_dir):
    print('cached')
" 2>/dev/null | grep -q cached; then
        ok "Model '$model' already cached locally."
        return
    fi

    # Proxy hint
    if [[ -n "${https_proxy:-}" || -n "${HTTPS_PROXY:-}" ]]; then
        local proxy="${https_proxy:-${HTTPS_PROXY:-}}"
        info "Using proxy: $proxy"
    else
        warn "No https_proxy set. If download fails, try:"
        warn "  https_proxy=http://127.0.0.1:2080 bash install.sh --download-model"
    fi

    info "Downloading '$model' via sentence-transformers (this may take a while)..."
    if "$PYTHON" - <<PYEOF
import sys
try:
    from sentence_transformers import SentenceTransformer
    print("Downloading $model...", flush=True)
    SentenceTransformer("$model")
    print("Download complete.")
except Exception as e:
    print(f"ERROR: {e}", file=sys.stderr)
    sys.exit(1)
PYEOF
    then
        ok "Model '$model' downloaded and cached."

        # Update service file if it differs from current model
        if [[ -f "$SERVICE_FILE" ]] && ! grep -q "MEMORY_MCP_EMBEDDING_MODEL=$model" "$SERVICE_FILE"; then
            info "Updating service to use model: $model"
            sed -i "s|^Environment=MEMORY_MCP_EMBEDDING_MODEL=.*|Environment=MEMORY_MCP_EMBEDDING_MODEL=$model|" "$SERVICE_FILE" || true
            # Add env line if missing
            if ! grep -q "MEMORY_MCP_EMBEDDING_MODEL" "$SERVICE_FILE"; then
                sed -i "/^Environment=MEMORY_MCP_NAMESPACE/a Environment=MEMORY_MCP_EMBEDDING_MODEL=$model" "$SERVICE_FILE"
            fi
            systemctl --user daemon-reload && ok "Service config updated."
        fi
    else
        error "Failed to download model '$model'. Check your network or proxy settings."
    fi
}

# ── Start / stop / restart service ───────────────────────────────────────────
do_start_service() {
    systemctl --user start "$SERVICE_NAME" && ok "Service started" || warn "Failed to start service"
}

do_stop_service() {
    systemctl --user stop "$SERVICE_NAME" && ok "Service stopped" || warn "Service was not running"
}

do_restart_service() {
    header "Restarting easy-memory-mcp Service"
    systemctl --user restart "$SERVICE_NAME" && ok "Service restarted" || warn "Failed to restart service"
    systemctl --user status "$SERVICE_NAME" --no-pager -l || true
}

# ── Restart Claude Code (kills and reminds user) ──────────────────────────────
do_restart_claude_code() {
    header "Restarting Claude Code Agents"
    local killed=0

    # Kill any running claude processes
    if pgrep -f "claude" &>/dev/null; then
        pkill -f "node.*claude" 2>/dev/null && killed=$((killed+1)) || true
        pkill -f "claude-code" 2>/dev/null && killed=$((killed+1)) || true
        pkill -f "claude --mcp" 2>/dev/null && killed=$((killed+1)) || true
        sleep 1
    fi

    # Kill any MCP server subprocesses started by Claude
    if pgrep -f "easy_memory_mcp" &>/dev/null; then
        pkill -f "easy_memory_mcp" 2>/dev/null || true
        ok "Killed existing easy_memory_mcp processes"
    fi

    if [[ $killed -gt 0 ]]; then
        ok "Sent stop signal to Claude Code processes"
    else
        info "No Claude Code processes found running"
    fi

    echo ""
    echo -e "${YELLOW}  Action required:${RESET}"
    echo -e "  • Restart Claude Code CLI:   ${BOLD}claude${RESET}"
    echo -e "  • Or restart VS Code / JetBrains IDE extension manually"
    echo -e "  • MCP 'memory' server will be picked up automatically on restart"
}

# ── Show status ───────────────────────────────────────────────────────────────
do_status() {
    header "Status"

    # Package
    if "$PYTHON" -c "import easy_memory_mcp; print(f'  Package : easy_memory_mcp {easy_memory_mcp.__version__}')" 2>/dev/null; then
        :
    else
        echo -e "  Package : ${RED}not installed${RESET}"
    fi

    # Storage
    if [[ -d "$MEMORY_PATH" ]]; then
        local count
        count=$(find "$MEMORY_PATH" -type f 2>/dev/null | wc -l)
        echo -e "  Storage : ${GREEN}$MEMORY_PATH${RESET} ($count files)"
    else
        echo -e "  Storage : ${RED}$MEMORY_PATH (missing)${RESET}"
    fi

    # Claude config
    if [[ -f "$CLAUDE_CONFIG" ]] && "$PYTHON" -c "
import json, sys
with open('$CLAUDE_CONFIG') as f:
    cfg = json.load(f)
sys.exit(0 if 'memory' in cfg.get('mcpServers', {}) else 1)
" 2>/dev/null; then
        echo -e "  Claude  : ${GREEN}MCP 'memory' registered${RESET}"
    else
        echo -e "  Claude  : ${YELLOW}MCP 'memory' not registered${RESET}"
    fi

    # Systemd service
    if command -v systemctl &>/dev/null; then
        local svc_status
        svc_status=$(systemctl --user is-active "$SERVICE_NAME" 2>/dev/null || echo "inactive")
        local svc_enabled
        svc_enabled=$(systemctl --user is-enabled "$SERVICE_NAME" 2>/dev/null || echo "disabled")
        if [[ "$svc_status" == "active" ]]; then
            echo -e "  Service : ${GREEN}active${RESET} (enabled: $svc_enabled)"
        else
            echo -e "  Service : ${YELLOW}$svc_status${RESET} (enabled: $svc_enabled)"
        fi
        if [[ -f "$LOG_FILE" ]]; then
            echo -e "  Log     : $LOG_FILE (last 3 lines)"
            tail -n 3 "$LOG_FILE" 2>/dev/null | sed 's/^/            /' || true
        fi
    else
        echo -e "  Service : ${YELLOW}systemd not available${RESET}"
    fi

    # Running processes
    if pgrep -fa "easy_memory_mcp" 2>/dev/null | grep -v grep; then
        echo -e "  Process : ${GREEN}running${RESET}"
    else
        echo -e "  Process : ${YELLOW}not running${RESET}"
    fi
}

# ── Uninstall ─────────────────────────────────────────────────────────────────
do_uninstall() {
    header "Uninstalling"

    # Stop and disable service
    if command -v systemctl &>/dev/null; then
        systemctl --user stop "$SERVICE_NAME" 2>/dev/null || true
        systemctl --user disable "$SERVICE_NAME" 2>/dev/null || true
        rm -f "$SERVICE_FILE"
        systemctl --user daemon-reload 2>/dev/null || true
        ok "Service removed"
    fi

    # Remove from Claude config
    if [[ -f "$CLAUDE_CONFIG" ]]; then
        check_python
        "$PYTHON" - <<PYEOF
import json, os
path = '$CLAUDE_CONFIG'
with open(path) as f:
    cfg = json.load(f)
cfg.get('mcpServers', {}).pop('memory', None)
with open(path, 'w') as f:
    json.dump(cfg, f, indent=2)
    f.write('\n')
print('[OK]    Removed memory MCP from $CLAUDE_CONFIG')
PYEOF
    fi

    # Uninstall package
    get_pip_flags 2>/dev/null || true
    "$PYTHON" -m pip uninstall -y easy-memory-mcp "${PIP_EXTRA_ARGS[@]}" 2>/dev/null || true
    ok "Package uninstalled"

    warn "Storage directory $MEMORY_PATH was NOT deleted (preserve your data)"
    warn "Delete manually if needed: rm -rf $MEMORY_PATH"
}

# ── Interactive Menu ──────────────────────────────────────────────────────────
show_menu() {
    echo ""
    echo -e "${BOLD}${BLUE}╔════════════════════════════════════════╗${RESET}"
    echo -e "${BOLD}${BLUE}║       easy_memory_mcp  Installer       ║${RESET}"
    echo -e "${BOLD}${BLUE}╚════════════════════════════════════════╝${RESET}"
    echo ""
    echo -e "  ${BOLD}Storage  :${RESET} $MEMORY_PATH"
    echo -e "  ${BOLD}Namespace:${RESET} $MEMORY_MCP_NAMESPACE"
    echo -e "  ${BOLD}Python   :${RESET} $PYTHON"
    echo ""
    echo -e "  ${CYAN}1)${RESET} Full install  (package + Claude MCP + systemd service)"
    echo -e "  ${CYAN}2)${RESET} Install package only"
    echo -e "  ${CYAN}3)${RESET} Register Claude Code MCP only"
    echo -e "  ${CYAN}4)${RESET} Install & enable systemd service (background HTTP server)"
    echo -e "  ${CYAN}5)${RESET} Start service"
    echo -e "  ${CYAN}6)${RESET} Stop service"
    echo -e "  ${CYAN}7)${RESET} Restart service"
    echo -e "  ${CYAN}8)${RESET} Restart Claude Code agents"
    echo -e "  ${CYAN}9)${RESET} Show status"
    echo -e "  ${CYAN}m)${RESET} Download embedding model"
    echo -e "  ${CYAN}u)${RESET} Uninstall"
    echo -e "  ${CYAN}q)${RESET} Quit"
    echo ""
}

run_menu() {
    while true; do
        show_menu
        prompt "Select option: "
        read -r choice
        case "$choice" in
            1)
                do_install_package
                do_register_claude
                do_install_service
                do_start_service
                echo ""
                ok "Full installation complete. Restart Claude Code to activate MCP."
                ;;
            2) do_install_package ;;
            3) do_register_claude ;;
            4) do_install_service && do_start_service ;;
            5) do_start_service ;;
            6) do_stop_service ;;
            7) do_restart_service ;;
            8) do_restart_claude_code ;;
            9) do_status ;;
            m|M) do_download_model ;;
            u|U) do_uninstall ;;
            q|Q) echo "Bye."; exit 0 ;;
            *) warn "Unknown option: $choice" ;;
        esac
        echo ""
        prompt "Press Enter to continue..."
        read -r
    done
}

# ── Entry point ───────────────────────────────────────────────────────────────
case "${1:-}" in
    --install)
        do_install_package
        do_register_claude
        do_install_service
        do_start_service
        echo ""
        ok "Done. Restart Claude Code to activate the MCP."
        ;;
    --uninstall) do_uninstall ;;
    --status)    do_status ;;
    --restart-service)  do_restart_service ;;
    --restart-agents)   do_restart_claude_code ;;
    --download-model)   do_download_model ;;
    "")          run_menu ;;
    *)           error "Unknown argument: $1. Use --install | --uninstall | --status | --restart-service | --restart-agents | --download-model" ;;
esac
