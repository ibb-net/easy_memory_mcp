from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from easy_memory_mcp.config import MemoryConfig
from easy_memory_mcp.store import MemoryStore
from tests.test_store import FakeEmbedder


@pytest.fixture()
def store(tmp_path):
    config = MemoryConfig(storage_path=tmp_path, embedding_dim=8)
    return MemoryStore(config, FakeEmbedder(dim=8))


@pytest.fixture(autouse=True)
def _patch_store(store):
    with patch("easy_memory_mcp.server.get_store", return_value=store):
        yield


def test_memory_save():
    from easy_memory_mcp.server import memory_save

    result = json.loads(memory_save("test content", type="user", tags=["t1"]))
    assert result["status"] == "saved"
    assert result["memory"]["content"] == "test content"


def test_memory_search(store):
    from easy_memory_mcp.server import memory_save, memory_search

    memory_save("searchable content", tags=["search"])
    result = json.loads(memory_search("searchable"))
    assert result["count"] >= 1


def test_memory_get(store):
    from easy_memory_mcp.server import memory_get, memory_save

    saved = json.loads(memory_save("get me"))
    mid = saved["memory"]["id"]
    result = json.loads(memory_get(mid))
    assert result["content"] == "get me"


def test_memory_get_not_found():
    from easy_memory_mcp.server import memory_get

    result = json.loads(memory_get("nonexistent"))
    assert "error" in result


def test_memory_update(store):
    from easy_memory_mcp.server import memory_save, memory_update

    saved = json.loads(memory_save("original"))
    mid = saved["memory"]["id"]
    result = json.loads(memory_update(mid, content="modified"))
    assert result["status"] == "updated"
    assert result["memory"]["content"] == "modified"


def test_memory_delete(store):
    from easy_memory_mcp.server import memory_delete, memory_save

    saved = json.loads(memory_save("delete me"))
    mid = saved["memory"]["id"]
    result = json.loads(memory_delete(mid))
    assert result["status"] == "deleted"


def test_memory_list(store):
    from easy_memory_mcp.server import memory_list, memory_save

    memory_save("item 1", type="user")
    memory_save("item 2", type="project")
    result = json.loads(memory_list())
    assert result["count"] == 2


def test_memory_consolidate(store):
    from easy_memory_mcp.server import memory_consolidate

    result = json.loads(memory_consolidate())
    assert "merged_groups" in result
