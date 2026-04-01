# Easy Memory MCP

A lightweight, local-first personal memory center for AI agents, powered by **LanceDB** and the **Model Context Protocol (MCP)**.

## What it does

Multiple agents (Claude Code, OpenClaw, etc.) can use this server as a shared long-term memory store. Memories are stored as text with semantic embeddings, enabling natural-language retrieval.

```
Agent A ──┐
Agent B ──┼──► MCP Server ──► LanceDB (~/memory-mcp/)
Agent C ──┘
```

## Key features

- **Semantic search** — find memories by meaning, not just keywords
- **Zero infrastructure** — LanceDB runs embedded, no database server needed
- **Deduplication** — automatically detects near-identical content
- **Consolidation** — merges similar memories to reduce noise
- **Multi-namespace** — logical isolation between agents or projects
- **Dual embedding backend** — local (offline) or OpenAI API

## Quick install

```bash
pip install easy-memory-mcp
```

Add to your Claude Code config (`~/.claude/claude_desktop_config.json`):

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

See [Getting Started](getting-started.md) for the full setup guide.
