from __future__ import annotations

import sys
from typing import Protocol

from .config import MemoryConfig


class EmbeddingBackend(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...
    def embed_one(self, text: str) -> list[float]: ...


class LocalEmbedding:
    """sentence-transformers backend with lazy model loading."""

    def __init__(self, model_name: str):
        self._model_name = model_name
        self._model = None

    @property
    def model(self):
        if self._model is None:
            print(f"Loading embedding model: {self._model_name} ...", file=sys.stderr)
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self._model_name)
            print("Embedding model loaded.", file=sys.stderr)
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        embeddings = self.model.encode(texts, normalize_embeddings=True)
        return embeddings.tolist()

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]


class OpenAIEmbedding:
    """OpenAI API embedding backend."""

    def __init__(self, api_key: str, model: str):
        self._api_key = api_key
        self._model = model
        self._client = None

    @property
    def client(self):
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(api_key=self._api_key)
        return self._client

    def embed(self, texts: list[str]) -> list[list[float]]:
        response = self.client.embeddings.create(input=texts, model=self._model)
        return [item.embedding for item in response.data]

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]


def create_embedding_backend(config: MemoryConfig) -> EmbeddingBackend:
    if config.embedding_backend == "openai" and config.openai_api_key:
        return OpenAIEmbedding(config.openai_api_key, config.openai_model)
    return LocalEmbedding(config.embedding_model)
