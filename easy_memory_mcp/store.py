from __future__ import annotations

import uuid
from datetime import datetime, timezone

import lancedb
import pyarrow as pa

from .config import MemoryConfig
from .embeddings import EmbeddingBackend


def build_schema(dim: int) -> pa.Schema:
    return pa.schema(
        [
            pa.field("id", pa.string()),
            pa.field("content", pa.string()),
            pa.field("type", pa.string()),
            pa.field("tags", pa.list_(pa.string())),
            pa.field("namespace", pa.string()),
            pa.field("source", pa.string()),
            pa.field("importance", pa.float32()),
            pa.field("access_count", pa.int32()),
            pa.field("created_at", pa.string()),
            pa.field("updated_at", pa.string()),
            pa.field("last_accessed_at", pa.string()),
            pa.field("vector", pa.list_(pa.float32(), dim)),
        ]
    )


NON_VECTOR_COLUMNS = [
    "id",
    "content",
    "type",
    "tags",
    "namespace",
    "source",
    "importance",
    "access_count",
    "created_at",
    "updated_at",
    "last_accessed_at",
]


def _sanitize(value: str) -> str:
    return value.replace("'", "''")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoryStore:
    def __init__(self, config: MemoryConfig, embedder: EmbeddingBackend):
        self._config = config
        self._embedder = embedder
        config.storage_path.mkdir(parents=True, exist_ok=True)
        self._db = lancedb.connect(str(config.storage_path))
        self._table = None

    @property
    def table(self):
        if self._table is None:
            if self._config.table_name in self._db.list_tables():
                self._table = self._db.open_table(self._config.table_name)
            else:
                schema = build_schema(self._config.embedding_dim)
                self._table = self._db.create_table(self._config.table_name, schema=schema)
        return self._table

    def _resolve_namespace(self, namespace: str | None) -> str:
        return namespace or self._config.default_namespace

    def _build_where(
        self,
        *,
        namespace: str | None = None,
        type: str | None = None,
        tags: list[str] | None = None,
    ) -> str | None:
        clauses = []
        if namespace is not None:
            clauses.append(f"namespace = '{_sanitize(namespace)}'")
        if type is not None:
            clauses.append(f"type = '{_sanitize(type)}'")
        if tags:
            for tag in tags:
                clauses.append(f"array_contains(tags, '{_sanitize(tag)}')")
        return " AND ".join(clauses) if clauses else None

    def _record_to_dict(self, record: dict) -> dict:
        return {k: v for k, v in record.items() if k not in ("vector", "_distance", "_rowid")}

    def save(
        self,
        content: str,
        *,
        type: str = "reference",
        tags: list[str] | None = None,
        namespace: str | None = None,
        source: str = "",
        importance: float = 0.5,
    ) -> dict:
        ns = self._resolve_namespace(namespace)
        vector = self._embedder.embed_one(content)

        # Dedup check
        try:
            where = f"namespace = '{_sanitize(ns)}'"
            results = (
                self.table.search(vector).where(where).limit(1).select(NON_VECTOR_COLUMNS).to_list()
            )
            if results:
                distance = results[0].get("_distance", float("inf"))
                # For normalized vectors: L2_distance = 2 * (1 - cosine_similarity)
                threshold_distance = 2 * (1 - self._config.dedup_threshold)
                if distance < threshold_distance:
                    existing = self._record_to_dict(results[0])
                    existing["_dedup"] = True
                    return existing
        except Exception:
            pass  # Empty table or search failure, proceed with save

        now = _now_iso()
        record = {
            "id": str(uuid.uuid4()),
            "content": content,
            "type": type,
            "tags": tags or [],
            "namespace": ns,
            "source": source,
            "importance": importance,
            "access_count": 0,
            "created_at": now,
            "updated_at": now,
            "last_accessed_at": now,
            "vector": vector,
        }
        self.table.add([record])
        return {k: v for k, v in record.items() if k != "vector"}

    def search(
        self,
        query: str,
        *,
        top_k: int | None = None,
        type: str | None = None,
        tags: list[str] | None = None,
        namespace: str | None = None,
    ) -> list[dict]:
        ns = self._resolve_namespace(namespace)
        vector = self._embedder.embed_one(query)
        limit = top_k or self._config.search_limit

        where = self._build_where(namespace=ns, type=type, tags=tags)
        q = self.table.search(vector).limit(limit).select(NON_VECTOR_COLUMNS)
        if where:
            q = q.where(where)
        results = q.to_list()

        output = []
        for r in results:
            d = self._record_to_dict(r)
            distance = r.get("_distance", 0)
            d["similarity"] = round(1 - distance / 2, 4)
            output.append(d)

        # Update access tracking
        self._update_access([r["id"] for r in output])
        return output

    def get(self, id: str) -> dict | None:
        try:
            results = (
                self.table.search()
                .where(f"id = '{_sanitize(id)}'", prefilter=True)
                .limit(1)
                .select(NON_VECTOR_COLUMNS)
                .to_list()
            )
        except Exception:
            return None
        if not results:
            return None
        self._update_access([id])
        return self._record_to_dict(results[0])

    def update(
        self,
        id: str,
        *,
        content: str | None = None,
        tags: list[str] | None = None,
        type: str | None = None,
        importance: float | None = None,
    ) -> dict | None:
        existing = self.get(id)
        if not existing:
            return None

        values: dict = {"updated_at": _now_iso()}
        if content is not None and content != existing["content"]:
            values["content"] = content
            values["vector"] = self._embedder.embed_one(content)
        if tags is not None:
            values["tags"] = tags
        if type is not None:
            values["type"] = type
        if importance is not None:
            values["importance"] = importance

        self.table.update(where=f"id = '{_sanitize(id)}'", values=values)

        existing.update({k: v for k, v in values.items() if k != "vector"})
        return existing

    def delete(self, id: str) -> bool:
        existing = self.get(id)
        if not existing:
            return False
        self.table.delete(f"id = '{_sanitize(id)}'")
        return True

    def list_memories(
        self,
        *,
        type: str | None = None,
        tags: list[str] | None = None,
        namespace: str | None = None,
        limit: int = 20,
    ) -> list[dict]:
        ns = self._resolve_namespace(namespace)
        where = self._build_where(namespace=ns, type=type, tags=tags)

        q = self.table.search().select(NON_VECTOR_COLUMNS).limit(limit)
        if where:
            q = q.where(where, prefilter=True)
        results = q.to_list()
        return [self._record_to_dict(r) for r in results]

    def consolidate(
        self,
        *,
        namespace: str | None = None,
        threshold: float = 0.85,
        limit: int = 100,
    ) -> dict:
        ns = self._resolve_namespace(namespace)
        where = f"namespace = '{_sanitize(ns)}'"

        # Fetch records with vectors
        results = self.table.search().where(where, prefilter=True).limit(limit).to_list()
        if len(results) < 2:
            return {"merged_groups": 0, "records_removed": 0, "records_remaining": len(results)}

        import numpy as np

        vectors = np.array([r["vector"] for r in results])
        # Cosine similarity for normalized vectors = dot product
        similarities = vectors @ vectors.T

        # Union-Find for clustering
        parent = list(range(len(results)))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[ra] = rb

        for i in range(len(results)):
            for j in range(i + 1, len(results)):
                if similarities[i, j] >= threshold:
                    union(i, j)

        # Group by cluster
        groups: dict[int, list[int]] = {}
        for i in range(len(results)):
            root = find(i)
            groups.setdefault(root, []).append(i)

        merged_groups = 0
        records_removed = 0

        for indices in groups.values():
            if len(indices) < 2:
                continue

            members = [results[i] for i in indices]
            # Keep the one with highest importance as primary
            members.sort(key=lambda m: m.get("importance", 0), reverse=True)
            primary = members[0]
            secondaries = members[1:]

            # Merge content
            contents = [primary["content"]]
            all_tags = set(primary.get("tags", []) or [])
            total_access = primary.get("access_count", 0)

            for sec in secondaries:
                if sec["content"] not in contents:
                    contents.append(sec["content"])
                all_tags.update(sec.get("tags", []) or [])
                total_access += sec.get("access_count", 0)

            merged_content = "\n---\n".join(contents)
            new_vector = self._embedder.embed_one(merged_content)

            now = _now_iso()

            # Delete all members then re-add the merged record
            for m in members:
                self.table.delete(f"id = '{_sanitize(m['id'])}'")

            merged_record = {
                "id": primary["id"],
                "content": merged_content,
                "type": primary.get("type", "reference"),
                "tags": list(all_tags),
                "namespace": primary.get("namespace", self._config.default_namespace),
                "source": primary.get("source", ""),
                "importance": primary.get("importance", 0.5),
                "access_count": total_access,
                "created_at": primary.get("created_at", now),
                "updated_at": now,
                "last_accessed_at": now,
                "vector": new_vector,
            }
            self.table.add([merged_record])

            merged_groups += 1
            records_removed += len(secondaries)

        remaining = len(results) - records_removed
        return {
            "merged_groups": merged_groups,
            "records_removed": records_removed,
            "records_remaining": remaining,
        }

    def _update_access(self, ids: list[str]) -> None:
        now = _now_iso()
        for id_ in ids:
            try:
                self.table.update(
                    where=f"id = '{_sanitize(id_)}'",
                    values_sql={
                        "last_accessed_at": f"'{now}'",
                        "access_count": "access_count + 1",
                    },
                )
            except Exception:
                pass
