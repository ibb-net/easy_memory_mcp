from __future__ import annotations

import hashlib

from easy_memory_mcp.config import MemoryConfig
from easy_memory_mcp.store import MemoryStore


class FakeEmbedder:
    """Deterministic embedder for tests. Same text -> same vector."""

    def __init__(self, dim: int = 8):
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        results = []
        for t in texts:
            h = hashlib.sha256(t.encode()).digest()
            vec = [float(b) / 255.0 for b in h[: self.dim]]
            norm = sum(x * x for x in vec) ** 0.5 or 1.0
            results.append([x / norm for x in vec])
        return results

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]


def make_store(tmp_path) -> MemoryStore:
    config = MemoryConfig(storage_path=tmp_path, embedding_dim=8)
    return MemoryStore(config, FakeEmbedder(dim=8))


def test_save_and_get(tmp_path):
    store = make_store(tmp_path)
    result = store.save("hello world", type="user", tags=["test"])
    assert result["content"] == "hello world"
    assert result["type"] == "user"
    assert "id" in result

    fetched = store.get(result["id"])
    assert fetched is not None
    assert fetched["content"] == "hello world"


def test_save_dedup(tmp_path):
    store = make_store(tmp_path)
    r1 = store.save("exact same content")
    r2 = store.save("exact same content")
    assert r2.get("_dedup") is True
    assert r2["id"] == r1["id"]


def test_search(tmp_path):
    store = make_store(tmp_path)
    store.save("python programming language", tags=["code"])
    store.save("java programming language", tags=["code"])
    store.save("cooking recipes", tags=["food"])

    results = store.search("programming", top_k=3)
    assert len(results) > 0
    assert all("similarity" in r for r in results)


def test_update(tmp_path):
    store = make_store(tmp_path)
    r = store.save("original content")
    updated = store.update(r["id"], content="updated content", tags=["new"])
    assert updated is not None
    assert updated["content"] == "updated content"
    assert updated["tags"] == ["new"]


def test_update_not_found(tmp_path):
    store = make_store(tmp_path)
    assert store.update("nonexistent-id", content="x") is None


def test_delete(tmp_path):
    store = make_store(tmp_path)
    r = store.save("to be deleted")
    assert store.delete(r["id"]) is True
    assert store.get(r["id"]) is None


def test_delete_not_found(tmp_path):
    store = make_store(tmp_path)
    assert store.delete("nonexistent-id") is False


def test_list_memories(tmp_path):
    store = make_store(tmp_path)
    store.save("memory one", type="user")
    store.save("memory two", type="project")
    store.save("memory three", type="user")

    all_mems = store.list_memories()
    assert len(all_mems) == 3

    user_mems = store.list_memories(type="user")
    assert all(m["type"] == "user" for m in user_mems)


def test_list_by_tags(tmp_path):
    store = make_store(tmp_path)
    store.save("tagged A", tags=["alpha"])
    store.save("tagged B", tags=["beta"])
    store.save("tagged AB", tags=["alpha", "beta"])

    results = store.list_memories(tags=["alpha"])
    assert len(results) >= 1
    assert all("alpha" in m["tags"] for m in results)


def test_consolidate(tmp_path):
    store = make_store(tmp_path)
    # Save identical content that will have identical vectors
    store.save("consolidate this content", importance=0.3)
    # Force a second record bypassing dedup by using a slightly different config
    store._config.dedup_threshold = 1.0  # disable dedup
    store.save("consolidate this content", importance=0.8)
    store._config.dedup_threshold = 0.95  # restore

    result = store.consolidate(threshold=0.9)
    assert result["merged_groups"] >= 1
    assert result["records_removed"] >= 1
