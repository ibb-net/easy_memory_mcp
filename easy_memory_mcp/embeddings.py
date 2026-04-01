"""Embedding backend abstraction for easy_memory_mcp.

Provides a unified interface for converting text into dense vectors.
Two concrete backends are available:

- :class:`LocalEmbedding` — sentence-transformers, runs fully offline.
- :class:`OpenAIEmbedding` — OpenAI Embeddings API, requires an API key.

Use :func:`create_embedding_backend` to instantiate the appropriate backend
from a :class:`~easy_memory_mcp.config.MemoryConfig`.
"""

from __future__ import annotations

import sys
from typing import Protocol

from .config import MemoryConfig


class EmbeddingBackend(Protocol):
    """Protocol that all embedding backends must satisfy.

    Both :class:`LocalEmbedding` and :class:`OpenAIEmbedding` implement
    this interface, allowing the rest of the codebase to be backend-agnostic.
    """

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts into dense vectors.

        Args:
            texts: List of strings to embed.

        Returns:
            List of float vectors, one per input text.
            Vectors are L2-normalised (unit length).
        """
        ...

    def embed_one(self, text: str) -> list[float]:
        """Embed a single text string.

        Convenience wrapper around :meth:`embed` for the common single-text case.

        Args:
            text: The string to embed.

        Returns:
            A single L2-normalised float vector.
        """
        ...


class LocalEmbedding:
    """Sentence-transformers embedding backend with lazy model loading.

    The underlying ``SentenceTransformer`` model is **not** loaded at
    construction time — it is loaded on the first call to :meth:`embed`.
    This keeps MCP server startup fast; the model is only pulled into memory
    when the first tool call that requires an embedding is made.

    Note:
        BAAI/bge-m3 is approximately 1.5 GB on disk. The first call after a
        cold start will take 10–30 seconds while the model loads.
    """

    def __init__(self, model_name: str):
        """Initialise the backend without loading the model.

        Args:
            model_name: HuggingFace model ID, e.g. ``"BAAI/bge-m3"``.
        """
        self._model_name = model_name
        self._model = None

    @property
    def model(self):
        """Lazily load and return the SentenceTransformer model.

        Prints a progress message to stderr on first load so the user
        knows the server is working rather than hanging.
        """
        if self._model is None:
            print(f"Loading embedding model: {self._model_name} ...", file=sys.stderr)
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self._model_name)
            print("Embedding model loaded.", file=sys.stderr)
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts using sentence-transformers.

        Vectors are L2-normalised so that dot-product equals cosine similarity,
        which is required for the dedup threshold calculation in
        :class:`~easy_memory_mcp.store.MemoryStore`.

        Args:
            texts: List of strings to embed.

        Returns:
            List of normalised float vectors.
        """
        embeddings = self.model.encode(texts, normalize_embeddings=True)
        return embeddings.tolist()

    def embed_one(self, text: str) -> list[float]:
        """Embed a single string.

        Args:
            text: The string to embed.

        Returns:
            A single normalised float vector.
        """
        return self.embed([text])[0]


class OpenAIEmbedding:
    """OpenAI API embedding backend.

    Uses the ``openai`` Python package (optional dependency). The client is
    instantiated lazily on first use.

    Note:
        Install the optional dependency with ``pip install easy-memory-mcp[openai]``.
    """

    def __init__(self, api_key: str, model: str):
        """Initialise the backend without creating the HTTP client.

        Args:
            api_key: OpenAI API key (``OPENAI_API_KEY`` env var).
            model: OpenAI embedding model name, e.g.
                ``"text-embedding-3-small"``.
        """
        self._api_key = api_key
        self._model = model
        self._client = None

    @property
    def client(self):
        """Lazily create and return the OpenAI client."""
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(api_key=self._api_key)
        return self._client

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts via the OpenAI Embeddings API.

        Args:
            texts: List of strings to embed.

        Returns:
            List of float vectors as returned by the API.
        """
        response = self.client.embeddings.create(input=texts, model=self._model)
        return [item.embedding for item in response.data]

    def embed_one(self, text: str) -> list[float]:
        """Embed a single string via the OpenAI Embeddings API.

        Args:
            text: The string to embed.

        Returns:
            A single float vector.
        """
        return self.embed([text])[0]


def create_embedding_backend(config: MemoryConfig) -> EmbeddingBackend:
    """Factory function that returns the appropriate embedding backend.

    Selects :class:`OpenAIEmbedding` when ``config.embedding_backend == "openai"``
    **and** an API key is present; otherwise falls back to :class:`LocalEmbedding`.

    Args:
        config: The application configuration.

    Returns:
        An :class:`EmbeddingBackend` instance ready for use.
    """
    if config.embedding_backend == "openai" and config.openai_api_key:
        return OpenAIEmbedding(config.openai_api_key, config.openai_model)
    return LocalEmbedding(config.embedding_model)
