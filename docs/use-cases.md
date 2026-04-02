# Use Cases

Easy Memory MCP enables AI agents to build persistent, searchable memory across sessions. Below are practical scenarios demonstrating how to integrate it into real workflows.

---

## Scenario 1: Personal Development Assistant

**Goal**: An AI coding assistant (Claude Code) remembers your preferences, project decisions, and technical context across sessions.

### Setup

Register the MCP server and add the [prompt template](https://github.com/ibb-net/easy_memory_mcp/blob/main/prompts/claude-code-memory.md) to your `CLAUDE.md`.

### Workflow

1. **Session starts** — the agent calls `memory_search` with context from your current request to load relevant memories.

2. **During conversation** — when you state a preference or make a decision, the agent saves it:
   ```
   memory_save(
       content="Project uses PostgreSQL for production, SQLite for tests",
       type="project",
       tags=["database", "testing"],
       importance=0.7
   )
   ```

3. **Next session** — you ask "How should I set up the database?" The agent searches memory and immediately recalls your PostgreSQL/SQLite split without you repeating it.

### What gets remembered

| Type | Examples |
|------|----------|
| `user` | "Prefers concise responses", "Uses vim keybindings" |
| `feedback` | "Don't add type annotations to unchanged code" |
| `project` | "API uses JWT auth with 24h expiry" |
| `reference` | "Deploy script is at scripts/deploy.sh" |

---

## Scenario 2: Multi-Agent Knowledge Sharing

**Goal**: Multiple AI agents (Claude Code, Cursor, custom agents) share a single memory store so knowledge learned by one agent is available to all.

### Architecture

```
┌──────────────┐   ┌──────────────┐   ┌──────────────┐
│  Claude Code  │   │    Cursor     │   │ Custom Agent  │
│  namespace:   │   │  namespace:   │   │  namespace:   │
│  "claude"     │   │  "cursor"     │   │  "bot"        │
└──────┬────────┘   └──────┬────────┘   └──────┬────────┘
       │                   │                   │
       └───────────┬───────┘───────────────────┘
                   │
         ┌─────────▼──────────┐
         │  Easy Memory MCP    │
         │  (SSE on :8135)     │
         └─────────┬──────────┘
                   │
         ┌─────────▼──────────┐
         │      LanceDB        │
         └────────────────────┘
```

### How it works

- Each agent writes to its own **namespace** to avoid conflicts
- Cross-agent queries can target a specific namespace or search across all:
  ```
  # Agent A saves a finding
  memory_save(content="Auth service rate-limits to 100 req/min", namespace="claude", ...)

  # Agent B in Cursor can search across namespaces
  memory_search(query="rate limiting", namespace="claude")
  ```

### Use case: Team onboarding bot

A custom bot onboards new team members by searching the shared memory for project conventions, architecture decisions, and FAQ answers that were accumulated by developers using Claude Code over time.

---

## Scenario 3: Project Context Persistence

**Goal**: Maintain project-specific context that persists beyond a single coding session — architecture decisions, API contracts, deployment notes.

### Namespace per project

```bash
# Project A
MEMORY_MCP_NAMESPACE=project-alpha python -m easy_memory_mcp

# Project B
MEMORY_MCP_NAMESPACE=project-beta python -m easy_memory_mcp
```

Or pass `namespace` on each tool call for dynamic switching.

### What to store

```
memory_save(
    content="REST API follows JSON:API spec. All endpoints return {data, meta, errors}.",
    type="project",
    tags=["api", "conventions"],
    namespace="project-alpha",
    importance=0.8
)

memory_save(
    content="CI pipeline: GitHub Actions → pytest → ruff → docker build → deploy to staging",
    type="reference",
    tags=["ci", "deployment"],
    namespace="project-alpha",
    importance=0.7
)
```

### Benefit

When you switch between projects and come back weeks later, your agent already knows the project's conventions, tech stack, and past decisions.

---

## Scenario 4: Feedback Loop & Self-Improvement

**Goal**: The agent learns from corrections and improves over time.

### How it works

1. **User corrects the agent**:
   > "Don't use `any` type in TypeScript — always define proper interfaces."

2. **Agent saves the feedback**:
   ```
   memory_save(
       content="Never use 'any' type in TypeScript. Always define proper interfaces.",
       type="feedback",
       tags=["typescript", "code-style"],
       importance=0.9
   )
   ```

3. **Future sessions** — when the agent writes TypeScript, it searches for relevant feedback and avoids repeating the mistake.

### Memory consolidation

Over time, similar feedback accumulates. Use `memory_consolidate` to merge:

```
memory_consolidate(namespace="default", threshold=0.85)
# Merges "avoid any type" + "use interfaces not any" into one record
```

---

## Scenario 5: Research & Reference Library

**Goal**: Build a searchable knowledge base of technical references, solutions, and snippets discovered during development.

### Storing references

```
memory_save(
    content="To fix 'CORS missing Allow-Origin' in FastAPI: add CORSMiddleware with allow_origins=['*'] for dev",
    type="reference",
    tags=["fastapi", "cors", "debugging"],
    importance=0.6
)

memory_save(
    content="LanceDB full-text search: table.search('query', query_type='fts') — requires create_fts_index() first",
    type="reference",
    tags=["lancedb", "search"],
    importance=0.7
)
```

### Retrieving later

```
memory_search(query="how to handle CORS errors in Python web framework")
# Returns the FastAPI CORS solution even though the query doesn't mention FastAPI
```

This works because the search is **semantic** — it matches by meaning, not keywords.

---

## Scenario 6: Automated Workflow with Memory Hooks

**Goal**: Integrate memory operations into automated CI/CD or development workflows.

### Example: Post-deploy memory update

After a successful deployment, a script saves the deployment info:

```python
import subprocess, json

result = subprocess.run(
    ["python", "-m", "easy_memory_mcp"],
    input=json.dumps({
        "jsonrpc": "2.0",
        "method": "tools/call",
        "params": {
            "name": "memory_save",
            "arguments": {
                "content": f"Deployed v2.3.1 to production on 2026-04-02",
                "type": "project",
                "tags": ["deployment", "production"],
                "importance": 0.8
            }
        },
        "id": 1
    }),
    capture_output=True, text=True
)
```

### Example: Health-check with memory context

Use the `/health` endpoint alongside memory search to build monitoring dashboards that incorporate historical context.

---

## Tips for Effective Memory Usage

1. **Be specific** — "User prefers pytest with verbose output" is better than "testing preferences"
2. **Use tags consistently** — establish a tagging convention (e.g., `["domain", "context"]`)
3. **Set importance thoughtfully** — 0.5 for general info, 0.7 for confirmed preferences, 0.9+ for critical rules
4. **Consolidate regularly** — run `memory_consolidate` periodically to merge duplicates
5. **Namespace by project** — prevents cross-project context bleed
6. **Don't save** credentials, temporary debugging info, or speculative assumptions
