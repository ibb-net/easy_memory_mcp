from __future__ import annotations

import json

from mcp.server.fastmcp import FastMCP

from .config import MemoryConfig
from .embeddings import create_embedding_backend
from .store import MemoryStore

server = FastMCP(
    "easy-memory-mcp",
    instructions="Personal memory store backed by LanceDB. Save, search, and manage memories.",
)

_store: MemoryStore | None = None


def get_store() -> MemoryStore:
    global _store
    if _store is None:
        config = MemoryConfig.from_env()
        embedder = create_embedding_backend(config)
        _store = MemoryStore(config, embedder)
    return _store


def _json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)


@server.tool(description="Store a new memory with auto-embedding and dedup check")
def memory_save(
    content: str,
    type: str = "reference",
    tags: list[str] | None = None,
    namespace: str | None = None,
    source: str = "",
    importance: float = 0.5,
) -> str:
    result = get_store().save(
        content, type=type, tags=tags, namespace=namespace, source=source, importance=importance
    )
    if result.get("_dedup"):
        return _json({"status": "duplicate", "existing": result})
    return _json({"status": "saved", "memory": result})


@server.tool(description="Semantic similarity search for memories")
def memory_search(
    query: str,
    top_k: int = 5,
    type: str | None = None,
    tags: list[str] | None = None,
    namespace: str | None = None,
) -> str:
    results = get_store().search(query, top_k=top_k, type=type, tags=tags, namespace=namespace)
    return _json({"count": len(results), "results": results})


@server.tool(description="Retrieve a memory by ID")
def memory_get(id: str) -> str:
    result = get_store().get(id)
    if result is None:
        return _json({"error": "Memory not found", "id": id})
    return _json(result)


@server.tool(description="Update content or metadata of a memory (re-embeds if content changes)")
def memory_update(
    id: str,
    content: str | None = None,
    tags: list[str] | None = None,
    type: str | None = None,
    importance: float | None = None,
) -> str:
    result = get_store().update(id, content=content, tags=tags, type=type, importance=importance)
    if result is None:
        return _json({"error": "Memory not found", "id": id})
    return _json({"status": "updated", "memory": result})


@server.tool(description="Delete a memory by ID")
def memory_delete(id: str) -> str:
    success = get_store().delete(id)
    if not success:
        return _json({"error": "Memory not found", "id": id})
    return _json({"status": "deleted", "id": id})


@server.tool(description="List memories with optional filtering by type, tags, or namespace")
def memory_list(
    type: str | None = None,
    tags: list[str] | None = None,
    namespace: str | None = None,
    limit: int = 20,
) -> str:
    results = get_store().list_memories(type=type, tags=tags, namespace=namespace, limit=limit)
    return _json({"count": len(results), "memories": results})


@server.tool(description="Consolidate similar memories to reduce redundancy")
def memory_consolidate(
    namespace: str | None = None,
    threshold: float = 0.85,
    limit: int = 100,
) -> str:
    result = get_store().consolidate(namespace=namespace, threshold=threshold, limit=limit)
    return _json(result)
