#!/usr/bin/env python3
"""
Easy Memory MCP — Quick Demo

This script demonstrates how to use the MemoryStore directly in Python,
outside of the MCP server. Useful for understanding the API, testing,
or building custom integrations.

Usage:
    pip install -e ".[dev]"
    python examples/demo.py
"""

import asyncio
import tempfile

from easy_memory_mcp.config import MemoryConfig
from easy_memory_mcp.embeddings import create_embedding_backend
from easy_memory_mcp.store import MemoryStore


async def main():
    # Use a temporary directory so we don't pollute real data
    with tempfile.TemporaryDirectory() as tmp_dir:
        print(f"Using temporary storage: {tmp_dir}\n")

        # --- 1. Initialize ---
        config = MemoryConfig.from_env()
        config.storage_path = tmp_dir

        backend = create_embedding_backend(config)
        store = MemoryStore(config, backend)

        # --- 2. Save memories ---
        print("=== Saving memories ===")

        m1 = await store.save(
            content="Project uses FastAPI for the REST backend",
            type="project",
            tags=["backend", "fastapi"],
            namespace="demo",
            source="demo-script",
            importance=0.7,
        )
        print(f"Saved: {m1['id'][:8]}... — {m1['content']}")

        m2 = await store.save(
            content="User prefers pytest with verbose output for all test runs",
            type="feedback",
            tags=["testing", "preferences"],
            namespace="demo",
            source="demo-script",
            importance=0.8,
        )
        print(f"Saved: {m2['id'][:8]}... — {m2['content']}")

        m3 = await store.save(
            content="Deploy to staging via: make deploy-staging",
            type="reference",
            tags=["deployment", "commands"],
            namespace="demo",
            source="demo-script",
            importance=0.6,
        )
        print(f"Saved: {m3['id'][:8]}... — {m3['content']}")

        # --- 3. Dedup check ---
        print("\n=== Deduplication ===")
        dup = await store.save(
            content="Project uses FastAPI for the REST API backend",
            type="project",
            tags=["backend"],
            namespace="demo",
        )
        if dup.get("_dedup"):
            print(f"Duplicate detected! Existing: {dup['id'][:8]}...")
        else:
            print(f"Saved as new: {dup['id'][:8]}...")

        # --- 4. Semantic search ---
        print("\n=== Semantic Search ===")
        results = await store.search(
            query="how to run tests",
            namespace="demo",
            top_k=3,
        )
        for r in results:
            print(f"  [{r['similarity']:.3f}] {r['content']}")

        # --- 5. Search by type filter ---
        print("\n=== Search with type filter ===")
        results = await store.search(
            query="deployment process",
            namespace="demo",
            type="reference",
            top_k=3,
        )
        for r in results:
            print(f"  [{r['similarity']:.3f}] {r['content']}")

        # --- 6. Update a memory ---
        print("\n=== Update ===")
        updated = await store.update(
            id=m3["id"],
            content="Deploy to staging: make deploy-staging (requires VPN)",
            tags=["deployment", "commands", "vpn"],
        )
        if updated:
            print(f"Updated: {updated['content']}")

        # --- 7. List memories ---
        print("\n=== List all memories ===")
        all_memories = await store.list_memories(namespace="demo")
        for m in all_memories:
            print(f"  [{m['type']:10s}] {m['content'][:60]}")

        # --- 8. Delete ---
        print("\n=== Delete ===")
        deleted = await store.delete(m1["id"])
        print(f"Deleted {m1['id'][:8]}...: {deleted}")

        remaining = await store.list_memories(namespace="demo")
        print(f"Remaining memories: {len(remaining)}")

        print("\nDemo complete!")


if __name__ == "__main__":
    asyncio.run(main())
