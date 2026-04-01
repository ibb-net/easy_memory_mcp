from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class MemoryConfig:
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
