# Configuration

All settings are read from environment variables. The table below lists every
variable, its default, and where it is used.

| Variable | Default | Description |
|---|---|---|
| `MEMORY_MCP_PATH` | `~/memory-mcp` | Directory for LanceDB data |
| `MEMORY_MCP_EMBEDDING_MODEL` | `BAAI/bge-m3` | HuggingFace model ID |
| `MEMORY_MCP_EMBEDDING_DIM` | `1024` | Vector dimension (must match model) |
| `MEMORY_MCP_SEARCH_LIMIT` | `5` | Default `top_k` for `memory_search` |
| `MEMORY_MCP_DEDUP_THRESHOLD` | `0.95` | Cosine similarity above which saves are rejected as duplicates |
| `MEMORY_MCP_NAMESPACE` | `default` | Default namespace when not specified by caller |
| `MEMORY_MCP_EMBEDDING_BACKEND` | `local` | `local` or `openai` |
| `OPENAI_API_KEY` | *(none)* | Required when backend is `openai` |
| `MEMORY_MCP_OPENAI_MODEL` | `text-embedding-3-small` | OpenAI model name |

## Using OpenAI embeddings

```json
{
  "mcpServers": {
    "memory": {
      "command": "python",
      "args": ["-m", "easy_memory_mcp"],
      "env": {
        "MEMORY_MCP_PATH": "/home/you/memory-mcp",
        "MEMORY_MCP_EMBEDDING_BACKEND": "openai",
        "MEMORY_MCP_EMBEDDING_DIM": "1536",
        "OPENAI_API_KEY": "sk-..."
      }
    }
  }
}
```

!!! note
    When switching embedding backends, existing records become incompatible
    because their vectors have a different dimension. Create a fresh
    `MEMORY_MCP_PATH` directory or delete the existing LanceDB table.

## Namespace isolation

Namespaces let multiple agents share one server without seeing each other's
memories. Set a unique namespace per agent:

```json
{
  "env": {
    "MEMORY_MCP_NAMESPACE": "claude-code"
  }
}
```

Or pass `namespace` explicitly on each tool call to override the default.
