# Easy Memory MCP

**English** | [中文](README_CN.md)

A lightweight, local-first personal memory center for AI agents, powered by **LanceDB** and the **Model Context Protocol (MCP)**.

Multiple agents (Claude Code, OpenClaw, Cursor, etc.) connect to this single MCP server to store and retrieve long-term memories via semantic vector search — no external database process required.

## Features

- **Semantic Search** — vector similarity search powered by LanceDB, not just keyword matching
- **Zero Infrastructure** — LanceDB is embedded, no separate DB server to run
- **Multi-Agent Shared Memory** — one memory store, many agents
- **Namespace Isolation** — memories are scoped per project or agent to prevent bleed-through
- **Chinese & English** — uses `BAAI/bge-m3` for high-quality bilingual embeddings
- **Local-First & Private** — all data stays on your machine at `~/memory-mcp/`
- **Deduplication** — automatic similarity check on save to avoid redundant memories
- **Memory Consolidation** — merge similar memories to keep the store clean

## Architecture

```
┌─────────────┐  ┌─────────────┐  ┌─────────────┐
│ Claude Code  │  │  OpenClaw   │  │  Cursor ...  │
└──────┬───────┘  └──────┬──────┘  └──────┬───────┘
       │    MCP (stdio/SSE)│               │
       └─────────┬─────────┘───────────────┘
                 │
       ┌─────────▼──────────┐
       │  Easy Memory MCP    │
       │  (Python + FastMCP) │
       ├────────────────────┤
       │  Memory Manager     │  ← dedup / consolidate / decay
       │  Embedding Engine   │  ← local model or API
       │  Namespace Router   │  ← multi-project isolation
       └─────────┬──────────┘
                 │
       ┌─────────▼──────────┐
       │      LanceDB        │
       │   ~/memory-mcp/     │
       │  (embedded, local)  │
       └────────────────────┘
```

## Quick Start

### Install

```bash
pip install easy-memory-mcp
```

Or install from source:

```bash
git clone https://github.com/ibb-net/easy_memory_mcp.git
cd easy_memory_mcp
pip install -e ".[dev]"
```

### Run

```bash
# stdio transport (default, for Claude Code / Cursor)
python -m easy_memory_mcp

# SSE transport (for web-based agents)
python -m easy_memory_mcp --transport sse --port 8135
```

### Register in Claude Code

Add to your MCP config (`~/.claude.json` or project `.mcp.json`):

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

## MCP Tools

| Tool | Description |
|---|---|
| `memory_save` | Store a new memory with auto-embedding and dedup check |
| `memory_search` | Semantic similarity search with optional type/tag/namespace filters |
| `memory_get` | Retrieve a memory by ID |
| `memory_update` | Update content or tags (re-embeds automatically) |
| `memory_delete` | Remove a memory by ID |
| `memory_list` | List memories with filtering by type, tags, or namespace |
| `memory_consolidate` | Merge similar memories to reduce redundancy |

### Example Usage (from an agent)

```
# Save a memory
memory_save(content="User prefers concise responses without emoji", type="feedback", tags=["style"], namespace="default")

# Search memories
memory_search(query="user communication preferences", top_k=5)

# List all feedback memories
memory_list(type="feedback", limit=20)
```

## Data Model

Each memory record contains:

| Field | Type | Description |
|---|---|---|
| `id` | string | UUID, auto-generated |
| `content` | string | The memory text |
| `type` | string | `user` / `feedback` / `project` / `reference` / `conversation` |
| `tags` | list[string] | Searchable tags |
| `namespace` | string | Project or agent scope (default: `"default"`) |
| `source` | string | Which agent created it (e.g. `"claude-code"`) |
| `importance` | float | 0–1 score, used for ranking and decay |
| `access_count` | int | Tracks how often this memory is retrieved |
| `created_at` | datetime | Creation timestamp |
| `updated_at` | datetime | Last modification timestamp |
| `last_accessed_at` | datetime | Last retrieval timestamp |

## Configuration

All configuration is via environment variables:

| Variable | Default | Description |
|---|---|---|
| `MEMORY_MCP_PATH` | `~/memory-mcp` | Directory for LanceDB data files |
| `MEMORY_EMBEDDING_MODEL` | `BAAI/bge-m3` | Sentence-transformers model name |
| `MEMORY_EMBEDDING_DIM` | `1024` | Embedding vector dimension |
| `MEMORY_DEDUP_THRESHOLD` | `0.95` | Similarity threshold for dedup (0–1) |
| `MEMORY_DEFAULT_NAMESPACE` | `default` | Default namespace for memories |
| `OPENAI_API_KEY` | _(unset)_ | Set to use OpenAI embeddings instead of local model |
| `MEMORY_OPENAI_MODEL` | `text-embedding-3-small` | OpenAI embedding model (if using API) |

## Tech Stack

- **[MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)** — Model Context Protocol server framework
- **[LanceDB](https://lancedb.com/)** — Embedded vector database (no server process)
- **[sentence-transformers](https://www.sbert.net/)** — Local embedding models (default: BGE-M3)
- **[PyArrow](https://arrow.apache.org/docs/python/)** — LanceDB schema and data handling

## Comparison with Alternatives

| Feature | Easy Memory MCP | Official MCP Memory | mcp-memory-service | Mem0 |
|---|---|---|---|---|
| Vector semantic search | Yes | No (keyword only) | Yes | Yes |
| Zero external deps | Yes (embedded DB) | Yes (JSON file) | No (ChromaDB) | No (Qdrant) |
| Chinese support | Yes (BGE-M3) | N/A | No | No |
| Namespace isolation | Yes | No | No | Weak |
| Memory consolidation | Yes | No | Yes | Yes |
| Local-first | Yes | Yes | Yes | Optional |

## Roadmap

- [x] Phase 1 — Core: LanceDB store, embedding engine, 6 MCP tools, tests
- [ ] Phase 2 — Enhanced: namespace isolation, dedup, consolidation, importance decay
- [ ] Phase 3 — Ecosystem: SSE transport, Claude Code hooks, import/export, Web UI

## License

MIT
