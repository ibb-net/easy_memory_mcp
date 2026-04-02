"""MCP server definition for easy_memory_mcp.

Exposes seven memory tools via the FastMCP framework. All tools return JSON
strings so that MCP clients receive structured, machine-parseable responses.

The :class:`~easy_memory_mcp.store.MemoryStore` singleton is initialised
lazily on the first tool call, which keeps MCP handshake latency near zero
even when the embedding model is large.

Tools
-----
- :func:`memory_save` — store a memory (with dedup)
- :func:`memory_search` — semantic similarity search
- :func:`memory_get` — retrieve by UUID
- :func:`memory_update` — update fields (re-embeds on content change)
- :func:`memory_delete` — remove by UUID
- :func:`memory_list` — list with optional filters
- :func:`memory_consolidate` — merge similar memories
"""

from __future__ import annotations

import json
import time

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse

from .config import MemoryConfig
from .embeddings import create_embedding_backend
from .store import MemoryStore

_START_TIME = time.time()

server = FastMCP(
    "easy-memory-mcp",
    instructions="Personal memory store backed by LanceDB. Save, search, and manage memories.",
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[
            "127.0.0.1:*", "localhost:*", "[::1]:*",
            "mcp-easymemory.ibb.net.cn", "mcp-easymemory.ibb.net.cn:*",
        ],
        allowed_origins=[
            "http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*",
            "https://mcp-easymemory.ibb.net.cn", "https://mcp-easymemory.ibb.net.cn:*",
        ],
    ),
)


@server.custom_route("/health", methods=["GET"])
async def health(request: Request) -> JSONResponse:
    config = MemoryConfig.from_env()
    return JSONResponse({
        "status": "ok",
        "uptime_seconds": round(time.time() - _START_TIME, 1),
        "namespace": config.default_namespace,
        "storage_path": str(config.storage_path),
    })

# Module-level store singleton — populated on first tool call
_store: MemoryStore | None = None


def get_store() -> MemoryStore:
    """Return the global :class:`~easy_memory_mcp.store.MemoryStore` instance.

    Creates the store (and therefore loads config and prepares the embedding
    backend) on first call. Subsequent calls return the cached instance.

    Returns:
        The application-wide :class:`~easy_memory_mcp.store.MemoryStore`.
    """
    global _store
    if _store is None:
        config = MemoryConfig.from_env()
        embedder = create_embedding_backend(config)
        _store = MemoryStore(config, embedder)
    return _store


def _json(obj) -> str:
    """Serialise ``obj`` to a compact JSON string.

    Uses ``default=str`` so that non-serialisable types (e.g. datetimes)
    are converted to strings rather than raising.

    Args:
        obj: Any JSON-serialisable object.

    Returns:
        A UTF-8 JSON string.
    """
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
    """Store a memory and return the saved record as JSON.

    If a near-identical memory already exists in the namespace (cosine
    similarity ≥ ``MEMORY_MCP_DEDUP_THRESHOLD``), the existing record is
    returned with ``"status": "duplicate"`` instead of inserting a new row.

    Args:
        content: Text content to remember.
        type: Memory category (``user``, ``feedback``, ``project``,
            ``reference``).
        tags: Optional labels for later filtering.
        namespace: Logical scope. Defaults to ``MEMORY_MCP_NAMESPACE``.
        source: Free-text origin descriptor.
        importance: Priority weight [0, 1].

    Returns:
        JSON with ``{"status": "saved", "memory": {...}}`` on success, or
        ``{"status": "duplicate", "existing": {...}}`` when dedup fires.
    """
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
    """Search memories by semantic similarity and return ranked results.

    Args:
        query: Natural-language query string.
        top_k: Maximum number of results to return.
        type: Restrict results to this memory type.
        tags: Restrict results to records containing all listed tags.
        namespace: Restrict results to this namespace.

    Returns:
        JSON with ``{"count": N, "results": [...]}`` where each result
        contains the memory fields plus a ``similarity`` score in [0, 1].
    """
    results = get_store().search(query, top_k=top_k, type=type, tags=tags, namespace=namespace)
    return _json({"count": len(results), "results": results})


@server.tool(description="Retrieve a memory by ID")
def memory_get(id: str) -> str:
    """Retrieve a single memory record by its UUID.

    Args:
        id: UUID of the memory to fetch.

    Returns:
        JSON memory dict on success, or ``{"error": "...", "id": "..."}``
        if the record was not found.
    """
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
    """Update one or more fields of an existing memory.

    Only the fields explicitly provided are changed. If ``content`` is
    updated, the record is automatically re-embedded.

    Args:
        id: UUID of the memory to update.
        content: New text content, or ``None`` to leave unchanged.
        tags: Replacement tag list, or ``None`` to leave unchanged.
        type: New type, or ``None`` to leave unchanged.
        importance: New importance weight, or ``None`` to leave unchanged.

    Returns:
        JSON with ``{"status": "updated", "memory": {...}}`` on success,
        or an error dict if the record was not found.
    """
    result = get_store().update(id, content=content, tags=tags, type=type, importance=importance)
    if result is None:
        return _json({"error": "Memory not found", "id": id})
    return _json({"status": "updated", "memory": result})


@server.tool(description="Delete a memory by ID")
def memory_delete(id: str) -> str:
    """Delete a memory record permanently.

    Args:
        id: UUID of the memory to delete.

    Returns:
        JSON with ``{"status": "deleted", "id": "..."}`` on success,
        or an error dict if the record was not found.
    """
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
    """List memory records without semantic ranking.

    Args:
        type: Restrict to this memory type.
        tags: Restrict to records containing all listed tags.
        namespace: Restrict to this namespace.
        limit: Maximum number of records to return.

    Returns:
        JSON with ``{"count": N, "memories": [...]}``.
    """
    results = get_store().list_memories(type=type, tags=tags, namespace=namespace, limit=limit)
    return _json({"count": len(results), "memories": results})


@server.tool(description="Consolidate similar memories to reduce redundancy")
def memory_consolidate(
    namespace: str | None = None,
    threshold: float = 0.85,
    limit: int = 100,
) -> str:
    """Merge clusters of similar memories to reduce redundancy.

    Fetches up to ``limit`` records from the namespace, computes pairwise
    cosine similarities, clusters records above ``threshold``, and merges
    each cluster into a single consolidated record.

    Args:
        namespace: Namespace to consolidate.
        threshold: Minimum cosine similarity to merge two records [0, 1].
            Lower values produce more aggressive consolidation.
        limit: Maximum number of records to inspect (affects O(n²) cost).

    Returns:
        JSON with ``merged_groups``, ``records_removed``,
        and ``records_remaining`` counts.
    """
    result = get_store().consolidate(namespace=namespace, threshold=threshold, limit=limit)
    return _json(result)
