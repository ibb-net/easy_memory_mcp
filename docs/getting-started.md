# Getting Started

## One-Click Install (Recommended)

```bash
git clone https://github.com/ibb-net/easy_memory_mcp.git
cd easy_memory_mcp
bash install.sh
```

The interactive menu provides: package install, MCP registration, systemd service, and model download.

## Manual Installation

```bash
pip install easy-memory-mcp
```

For OpenAI embeddings support:

```bash
pip install "easy-memory-mcp[openai]"
```

## Register with MCP Clients

**Claude Code** (SSE, recommended):

```bash
claude mcp add memory -s user --transport sse http://localhost:8135/sse
```

**Claude Code** (stdio, via config `~/.claude/claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "memory": {
      "command": "python",
      "args": ["-m", "easy_memory_mcp"],
      "env": {
        "MEMORY_MCP_PATH": "/home/you/memory-mcp"
      }
    }
  }
}
```

**Cursor / Windsurf** (`.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "memory": {
      "url": "http://localhost:8135/sse"
    }
  }
}
```

**Remote access** (via HTTPS reverse proxy):

```json
{
  "mcpServers": {
    "memory": {
      "url": "https://your-domain.com/sse"
    }
  }
}
```

Restart the client after registration. The server appears as the `memory` MCP.

## First use

Save a memory:

```
memory_save("Prefer pytest over unittest for all new test files", type="feedback")
```

Search for it later:

```
memory_search("testing preferences")
```

## Running the server

```bash
# stdio (for MCP clients that spawn subprocesses)
python -m easy_memory_mcp

# SSE over HTTP (persistent service, recommended)
python -m easy_memory_mcp --transport sse --port 8135

# Streamable HTTP (newest standard, recommended for remote)
python -m easy_memory_mcp --transport streamable-http --port 8135
```

## Health check

```bash
curl http://localhost:8135/health
```

## Development setup

```bash
git clone https://github.com/ibb-net/easy_memory_mcp.git
cd easy_memory_mcp
pip install -e ".[dev]"
pytest          # run tests
ruff check .    # lint
```

!!! note "Embedding model"
    The default model (BAAI/bge-m3, ~1.5 GB) must be downloaded before first
    use. Run `bash install.sh --download-model` or let it download on first
    start. For SSE/HTTP transports, the model is preloaded at startup so tool
    calls respond immediately.
