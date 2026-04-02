# Claude Code Memory Workflow

> Copy the content below into your project's `CLAUDE.md` or `~/.claude/CLAUDE.md` (global).

---

## Memory Integration

This project uses Easy Memory MCP as a shared long-term memory store.

### Memory Retrieval

- At the start of each conversation, call `memory_search` with relevant keywords from the user's request to check for prior context, preferences, or decisions.
- Use `top_k: 5` for general queries; increase to `8` for complex multi-topic requests.
- Incorporate retrieved memories into your response — respect stored preferences and avoid contradicting past decisions.

### Memory Storage

Save information to memory when any of these conditions are met:

- User explicitly states a preference (coding style, language, tool choices)
- User provides long-term personal or project facts
- A project decision or convention is confirmed
- User explicitly asks you to remember something

Use these parameters:

| Parameter | Guideline |
|-----------|-----------|
| `type` | `user` (personal facts), `feedback` (preferences/corrections), `project` (decisions/conventions), `reference` (external resources) |
| `tags` | At least 2 tags — domain + context (e.g. `["python", "testing"]`) |
| `importance` | `0.5` default, `0.7` confirmed preference, `0.9+` critical rule |

### Do NOT Save

- Sensitive credentials (tokens, passwords, API keys)
- One-time or temporary information
- Unconfirmed assumptions
- Information already derivable from the codebase

### After Saving

Briefly acknowledge what was saved, e.g. "Noted: you prefer pytest over unittest."
