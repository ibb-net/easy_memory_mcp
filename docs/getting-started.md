# Getting Started

## Installation

```bash
pip install easy-memory-mcp
```

For OpenAI embeddings support:

```bash
pip install "easy-memory-mcp[openai]"
```

## Register with Claude Code

Add to `~/.claude/claude_desktop_config.json`:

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

Restart Claude Code. The server appears as the `memory` MCP.

## First use

Save a memory:

```
memory_save("Prefer pytest over unittest for all new test files", type="feedback")
```

Search for it later:

```
memory_search("testing preferences")
```

## Running manually

```bash
# stdio (for MCP clients)
python -m easy_memory_mcp

# SSE over HTTP (for testing in a browser or HTTP client)
python -m easy_memory_mcp --transport sse --port 8135
```

## Development setup

```bash
git clone https://github.com/ibb-net/easy_memory_mcp.git
cd easy_memory_mcp
pip install -e ".[dev]"
pytest          # run tests
ruff check .    # lint
```

!!! note "First-call latency"
    The default embedding model (BAAI/bge-m3, ~1.5 GB) is loaded lazily on
    the **first tool call**. Subsequent calls use the cached model. Expect
    10–30 seconds on a cold start.
