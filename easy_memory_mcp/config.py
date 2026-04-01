"""Configuration module for easy_memory_mcp.

All settings are read from environment variables at startup via
:meth:`MemoryConfig.from_env`. Defaults are chosen for a local-first,
zero-infrastructure deployment.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class MemoryConfig:
    """Runtime configuration for the memory MCP server.

    Attributes:
        storage_path: Directory where LanceDB data is stored on disk.
        embedding_model: HuggingFace model ID used by the local embedding backend.
        embedding_dim: Dimension of the embedding vectors produced by the model.
            Must match the chosen model (e.g. 1024 for BAAI/bge-m3).
        search_limit: Default number of results returned by ``memory_search``
            when ``top_k`` is not specified.
        dedup_threshold: Cosine-similarity threshold above which an incoming
            ``memory_save`` is treated as a duplicate of an existing record.
            Range [0, 1]; higher = stricter dedup.
        default_namespace: Namespace used when callers omit the ``namespace``
            argument. Namespaces provide logical isolation between agents.
        embedding_backend: Which embedding provider to use.
            ``"local"`` uses sentence-transformers (default, offline);
            ``"openai"`` uses the OpenAI Embeddings API.
        openai_api_key: API key for OpenAI. Required when
            ``embedding_backend == "openai"``.
        openai_model: OpenAI embedding model name, e.g.
            ``"text-embedding-3-small"``.
        table_name: Name of the LanceDB table that stores memory records.
    """

    storage_path: Path = field(default_factory=lambda: Path.home() / "memory-mcp")
    embedding_model: str = "BAAI/bge-m3"
    embedding_dim: int = 1024
    search_limit: int = 5
    dedup_threshold: float = 0.95
    default_namespace: str = "default"
    embedding_backend: str = "local"  # "local" or "openai"
    openai_api_key: str | None = None
    openai_model: str = "text-embedding-3-small"
    table_name: str = "memories"

    @classmethod
    def from_env(cls) -> MemoryConfig:
        """Create a :class:`MemoryConfig` by reading environment variables.

        Environment variables and their defaults:

        | Variable | Default |
        |---|---|
        | ``MEMORY_MCP_PATH`` | ``~/memory-mcp`` |
        | ``MEMORY_MCP_EMBEDDING_MODEL`` | ``BAAI/bge-m3`` |
        | ``MEMORY_MCP_EMBEDDING_DIM`` | ``1024`` |
        | ``MEMORY_MCP_SEARCH_LIMIT`` | ``5`` |
        | ``MEMORY_MCP_DEDUP_THRESHOLD`` | ``0.95`` |
        | ``MEMORY_MCP_NAMESPACE`` | ``default`` |
        | ``MEMORY_MCP_EMBEDDING_BACKEND`` | ``local`` |
        | ``OPENAI_API_KEY`` | *(none)* |
        | ``MEMORY_MCP_OPENAI_MODEL`` | ``text-embedding-3-small`` |

        Returns:
            A fully populated :class:`MemoryConfig` instance.
        """
        return cls(
            storage_path=Path(os.environ.get("MEMORY_MCP_PATH", str(Path.home() / "memory-mcp"))),
            embedding_model=os.environ.get("MEMORY_MCP_EMBEDDING_MODEL", "BAAI/bge-m3"),
            embedding_dim=int(os.environ.get("MEMORY_MCP_EMBEDDING_DIM", "1024")),
            search_limit=int(os.environ.get("MEMORY_MCP_SEARCH_LIMIT", "5")),
            dedup_threshold=float(os.environ.get("MEMORY_MCP_DEDUP_THRESHOLD", "0.95")),
            default_namespace=os.environ.get("MEMORY_MCP_NAMESPACE", "default"),
            embedding_backend=os.environ.get("MEMORY_MCP_EMBEDDING_BACKEND", "local"),
            openai_api_key=os.environ.get("OPENAI_API_KEY"),
            openai_model=os.environ.get("MEMORY_MCP_OPENAI_MODEL", "text-embedding-3-small"),
        )
