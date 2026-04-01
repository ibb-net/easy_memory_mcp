# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A personal memory MCP (Model Context Protocol) server backed by LanceDB. Multiple agents (Claude Code, OpenClaw, etc.) use this as a shared long-term memory store. Memory data is persisted to `~/memory-mcp/`.

## Architecture

**MCP server** exposing memory tools over stdio (or HTTP) that agents call to store and retrieve memories using vector similarity search via LanceDB.

Key design decisions:
- LanceDB is the vector store — no external DB process required (embedded)
- Memory storage path: `~/memory-mcp/` (configurable via env var `MEMORY_MCP_PATH`)
- Each memory record has: `id`, `content` (text), `embedding` (vector), `type` (user/feedback/project/reference), `tags`, `created_at`, `updated_at`
- Embeddings generated locally or via API (configured per deployment)

## MCP Tools to Expose

- `memory_save` — store a new memory with auto-embedding
- `memory_search` — vector similarity search by query text
- `memory_get` — retrieve by ID
- `memory_update` — update content/tags of existing memory
- `memory_delete` — remove a memory by ID
- `memory_list` — list memories filtered by type or tags

## Technology Stack

Python-based implementation:
- `mcp` — MCP server SDK (`pip install mcp`)
- `lancedb` — embedded vector database
- `sentence-transformers` or OpenAI embeddings — for vectorizing memory content
- `pyarrow` — LanceDB schema definition

## Development Commands

```bash
# Install dependencies
pip install -e ".[dev]"

# Run MCP server (stdio transport)
python -m lancedb_memory_mcp

# Run with HTTP transport (for testing)
python -m lancedb_memory_mcp --transport http --port 8765

# Run tests
pytest

# Lint
ruff check .
ruff format --check .
```

## Project Structure (planned)

```
lancedb_memory_mcp/
├── __init__.py
├── __main__.py       # Entry point, parses args, starts MCP server
├── server.py         # MCP server definition, tool handlers
├── store.py          # LanceDB wrapper — schema, CRUD, vector search
├── embeddings.py     # Embedding backend abstraction
└── config.py         # Config from env vars
tests/
├── test_store.py
└── test_server.py
pyproject.toml
```

## MCP Client Configuration

To register this server in Claude Code (`~/.claude/claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "memory": {
      "command": "python",
      "args": ["-m", "lancedb_memory_mcp"],
      "env": {
        "MEMORY_MCP_PATH": "/home/ibb/memory-mcp"
      }
    }
  }
}
```

## LanceDB Schema

```python
import pyarrow as pa

schema = pa.schema([
    pa.field("id", pa.string()),
    pa.field("content", pa.string()),
    pa.field("type", pa.string()),          # user/feedback/project/reference
    pa.field("tags", pa.list_(pa.string())),
    pa.field("vector", pa.list_(pa.float32(), 384)),  # embedding dim
    pa.field("created_at", pa.timestamp("us")),
    pa.field("updated_at", pa.timestamp("us")),
])
```
