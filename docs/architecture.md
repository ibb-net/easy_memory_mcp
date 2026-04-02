# Architecture

This document explains how Easy Memory MCP is designed, how data flows through the system, and why key decisions were made.

## System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        MCP Clients                              │
│                                                                 │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │ Claude Code  │  │   Cursor    │  │ Custom Agent │  ...        │
│  └──────┬───────┘  └──────┬──────┘  └──────┬───────┘            │
│         │                 │                │                     │
│         └────────┬────────┘────────────────┘                    │
│                  │                                               │
│            MCP Protocol                                          │
│         (stdio / SSE / HTTP)                                     │
└──────────────────┬──────────────────────────────────────────────┘
                   │
┌──────────────────▼──────────────────────────────────────────────┐
│                    Easy Memory MCP Server                        │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                    server.py                             │    │
│  │   FastMCP server — registers 7 tool handlers            │    │
│  │   Parses arguments, validates input, returns JSON       │    │
│  └───────────────────────┬─────────────────────────────────┘    │
│                          │                                       │
│  ┌───────────────────────▼─────────────────────────────────┐    │
│  │                     store.py                             │    │
│  │   MemoryStore — CRUD, search, dedup, consolidation      │    │
│  │   Manages LanceDB table, schema, filtering              │    │
│  └──────────┬────────────────────────────┬─────────────────┘    │
│             │                            │                       │
│  ┌──────────▼──────────┐    ┌────────────▼────────────────┐     │
│  │   embeddings.py      │    │        config.py            │     │
│  │   EmbeddingBackend   │    │   MemoryConfig (env vars)   │     │
│  │   - LocalEmbedding   │    │   Reads 9 env variables     │     │
│  │   - OpenAIEmbedding  │    │   with sensible defaults    │     │
│  └──────────┬───────────┘    └─────────────────────────────┘    │
│             │                                                    │
└─────────────┼────────────────────────────────────────────────────┘
              │
┌─────────────▼──────────────────────────────────────────────┐
│                        Storage                              │
│                                                             │
│  ┌────────────────────┐    ┌─────────────────────────┐     │
│  │  sentence-transformers │  │       LanceDB            │     │
│  │  (BAAI/bge-m3)     │    │   ~/memory-mcp/           │     │
│  │  1024-dim vectors   │    │   Embedded, file-based    │     │
│  └────────────────────┘    └─────────────────────────┘     │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

## Module Responsibilities

### `server.py` — MCP Interface

The entry point for all agent interactions. Uses [FastMCP](https://github.com/modelcontextprotocol/python-sdk) to expose 7 tools:

| Tool | Handler logic |
|------|---------------|
| `memory_save` | Validates input → calls `store.save()` → returns saved/duplicate status |
| `memory_search` | Embeds query → calls `store.search()` → returns ranked results with similarity |
| `memory_get` | Calls `store.get()` → returns record or error |
| `memory_update` | Calls `store.update()` → re-embeds if content changed |
| `memory_delete` | Calls `store.delete()` → returns success/failure |
| `memory_list` | Calls `store.list_memories()` → returns filtered records |
| `memory_consolidate` | Calls `store.consolidate()` → merges similar records |

All responses are JSON strings. Errors return `{"error": "message"}`.

A singleton `_store` instance is lazily initialized on the first tool call, ensuring the embedding model is only loaded once.

### `store.py` — Storage Engine

The core data layer wrapping LanceDB. Responsibilities:

- **Schema management** — creates the LanceDB table with a PyArrow schema on first use
- **CRUD operations** — save, get, update, delete individual records
- **Vector search** — approximate nearest neighbor (ANN) search via LanceDB
- **Deduplication** — on save, checks if a near-identical record already exists (cosine similarity >= threshold)
- **Consolidation** — O(n^2) pairwise similarity with union-find clustering to merge similar records
- **Access tracking** — increments `access_count` and updates `last_accessed_at` on retrieval
- **Namespace filtering** — all queries are scoped to a namespace via LanceDB `where` clauses

### `embeddings.py` — Vector Generation

Abstracts the embedding backend behind a protocol:

```python
class EmbeddingBackend(Protocol):
    def embed(self, text: str) -> list[float]: ...
    @property
    def dim(self) -> int: ...
```

Two implementations:

| Backend | Model | Dimensions | Latency | Requirements |
|---------|-------|-----------|---------|-------------|
| `LocalEmbedding` | BAAI/bge-m3 | 1024 | ~50ms/query | ~1.5 GB disk, GPU optional |
| `OpenAIEmbedding` | text-embedding-3-small | 1536 | ~200ms/query | API key, network |

The factory function `create_embedding_backend()` selects based on config. Both implementations use **lazy loading** — the model/client is initialized on the first `embed()` call.

### `config.py` — Configuration

A `MemoryConfig` dataclass populated from environment variables via the `from_env()` class method. No config files, no CLI flags for config — just env vars for simplicity and container compatibility.

## Data Flow

### Save Operation

```
Agent calls memory_save(content="...", type="user", tags=["pref"])
    │
    ▼
server.py: validate input, call store.save()
    │
    ▼
store.py: embed content → 1024-dim vector
    │
    ▼
store.py: search for nearest neighbor (dedup check)
    │
    ├── similarity >= 0.95 → return existing record (duplicate)
    │
    └── similarity < 0.95 → insert new record into LanceDB
        │
        ▼
    return saved record as JSON
```

### Search Operation

```
Agent calls memory_search(query="user preferences", top_k=5)
    │
    ▼
server.py: call store.search()
    │
    ▼
store.py: embed query → vector
    │
    ▼
store.py: ANN search in LanceDB with namespace filter
    │
    ▼
store.py: update access_count for each result
    │
    ▼
return results with similarity scores
```

### Consolidation

```
Agent calls memory_consolidate(threshold=0.85, limit=100)
    │
    ▼
store.py: load up to `limit` records from namespace
    │
    ▼
store.py: compute pairwise cosine similarities (O(n²))
    │
    ▼
store.py: union-find clustering for groups above threshold
    │
    ▼
store.py: for each cluster, keep highest-importance record
          merge content and tags from others
    │
    ▼
store.py: delete merged records, update surviving record
    │
    ▼
return { merged_groups, records_removed, records_remaining }
```

## Design Decisions

### Why LanceDB?

- **Embedded** — no separate database process to install or manage
- **File-based** — data lives in `~/memory-mcp/`, easy to back up or move
- **ANN search** — fast approximate nearest neighbor search built in
- **PyArrow schema** — typed, structured data alongside vectors
- **Zero config** — works out of the box with no tuning

### Why BAAI/bge-m3?

- **Multilingual** — strong Chinese and English support (critical for this project)
- **1024 dimensions** — good balance of quality and storage/compute cost
- **Open source** — no API key required, runs fully offline
- **State of the art** — competitive with commercial embedding APIs on MTEB benchmarks

### Why stdio + SSE + HTTP transports?

- **stdio** — simplest for MCP clients that spawn subprocesses (Claude Code default)
- **SSE** — persistent server for clients that connect via HTTP (Cursor, remote)
- **Streamable HTTP** — newest MCP standard, recommended for remote/multi-client setups

### Why environment variables for config?

- Simple — no config file parsing
- Container-friendly — works naturally with Docker, systemd, and process managers
- Composable — different env var sets per MCP client registration

### Why lazy model loading?

The embedding model (1.5 GB) takes several seconds to load. Lazy initialization means:

- **stdio mode**: model loads on first tool call (acceptable, since the process lifecycle is short)
- **SSE/HTTP mode**: model is preloaded at startup so subsequent requests are fast

## Performance Characteristics

| Operation | Complexity | Notes |
|-----------|-----------|-------|
| `memory_save` | O(1) + one ANN query | Dedup check adds one search |
| `memory_search` | O(log n) | LanceDB ANN search |
| `memory_get` | O(1) | Direct ID lookup |
| `memory_update` | O(1) + optional re-embed | Re-embeds only if content changes |
| `memory_delete` | O(1) | Direct ID delete |
| `memory_list` | O(n) | Sequential scan with filter |
| `memory_consolidate` | O(n^2) | Pairwise similarity, keep `limit` <= 200 |

For typical personal use (hundreds to low thousands of memories), all operations respond within milliseconds (except first call which loads the model).
