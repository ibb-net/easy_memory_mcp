"""LanceDB storage layer for easy_memory_mcp.

This module owns all database interactions: schema definition, CRUD operations,
vector similarity search, deduplication, and memory consolidation.

The central class is :class:`MemoryStore`. All public methods return plain
``dict`` objects (vector fields stripped) that are safe to serialise to JSON.

Schema
------
Each memory record has 11 user-visible fields plus a hidden ``vector`` column:

| Field | Type | Description |
|---|---|---|
| ``id`` | str (UUID) | Unique record identifier |
| ``content`` | str | The text body of the memory |
| ``type`` | str | Category: ``user / feedback / project / reference`` |
| ``tags`` | list[str] | Arbitrary searchable labels |
| ``namespace`` | str | Logical isolation scope (e.g. agent name) |
| ``source`` | str | Where the memory came from |
| ``importance`` | float32 | Priority weight [0, 1] |
| ``access_count`` | int32 | Number of times this record was retrieved |
| ``created_at`` | str (ISO 8601) | Creation timestamp (UTC) |
| ``updated_at`` | str (ISO 8601) | Last modification timestamp (UTC) |
| ``last_accessed_at`` | str (ISO 8601) | Last retrieval timestamp (UTC) |
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import lancedb
import pyarrow as pa

from .config import MemoryConfig
from .embeddings import EmbeddingBackend


def build_schema(dim: int) -> pa.Schema:
    """Build the PyArrow schema for the memories table.

    Timestamps are stored as ISO 8601 strings to avoid timezone
    serialisation issues with PyArrow's native timestamp type.

    Args:
        dim: Embedding vector dimension. Must match the chosen model.

    Returns:
        A :class:`pyarrow.Schema` ready to pass to ``lancedb.create_table``.
    """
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


# Columns returned to callers — the ``vector`` field is always stripped.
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
    """Escape single quotes in SQL string literals.

    Args:
        value: Raw user-supplied string.

    Returns:
        String safe to embed in a SQL ``WHERE`` clause.
    """
    return value.replace("'", "''")


def _now_iso() -> str:
    """Return the current UTC time as an ISO 8601 string.

    Returns:
        e.g. ``"2026-04-01T08:00:00+00:00"``
    """
    return datetime.now(timezone.utc).isoformat()


class MemoryStore:
    """High-level interface to the LanceDB memory table.

    Manages the full lifecycle of memory records: creation (with dedup),
    retrieval, update (with automatic re-embedding), deletion, listing,
    and consolidation of near-duplicate records.

    The underlying LanceDB table is created lazily on first access so that
    an empty ``storage_path`` is valid at construction time.

    Args:
        config: Application configuration.
        embedder: Embedding backend used to vectorise text content.
    """

    def __init__(self, config: MemoryConfig, embedder: EmbeddingBackend):
        self._config = config
        self._embedder = embedder
        config.storage_path.mkdir(parents=True, exist_ok=True)
        self._db = lancedb.connect(str(config.storage_path))
        self._table = None

    @property
    def table(self):
        """Lazily open or create the LanceDB memories table.

        On first access the table is either opened (if it already exists
        on disk) or created with :func:`build_schema`.
        """
        if self._table is None:
            existing = self._db.list_tables()
            existing_names = existing.tables if hasattr(existing, "tables") else list(existing)
            if self._config.table_name in existing_names:
                self._table = self._db.open_table(self._config.table_name)
            else:
                schema = build_schema(self._config.embedding_dim)
                self._table = self._db.create_table(self._config.table_name, schema=schema)
        return self._table

    def _resolve_namespace(self, namespace: str | None) -> str:
        """Return ``namespace`` if provided, else the configured default.

        Args:
            namespace: Caller-supplied namespace or ``None``.

        Returns:
            A non-None namespace string.
        """
        return namespace or self._config.default_namespace

    def _build_where(
        self,
        *,
        namespace: str | None = None,
        type: str | None = None,
        tags: list[str] | None = None,
    ) -> str | None:
        """Construct a SQL ``WHERE`` clause from optional filter parameters.

        Only non-``None`` parameters contribute a clause. Multiple clauses
        are joined with ``AND``. Tag filters use LanceDB's ``array_contains``
        function.

        Args:
            namespace: Filter to this namespace.
            type: Filter to this memory type.
            tags: Filter to records that contain **all** of these tags.

        Returns:
            A SQL filter string, or ``None`` if no filters were specified.
        """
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
        """Strip internal LanceDB fields from a raw result row.

        Removes ``vector``, ``_distance``, and ``_rowid`` so the returned
        dict contains only user-visible fields.

        Args:
            record: Raw row dict from a LanceDB query.

        Returns:
            Clean dict with only the 11 user-visible fields.
        """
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
        """Store a new memory record with automatic embedding and dedup.

        Before inserting, the method searches the namespace for the nearest
        existing record. If its cosine similarity exceeds
        ``config.dedup_threshold``, the existing record is returned unchanged
        with a ``"_dedup": True`` flag instead of creating a duplicate.

        Args:
            content: The text to remember.
            type: Memory category — one of ``user``, ``feedback``,
                ``project``, ``reference``.
            tags: Arbitrary labels for filtering.
            namespace: Logical scope. Defaults to
                ``config.default_namespace``.
            source: Free-text description of where this memory came from.
            importance: Priority weight in [0, 1]. Higher = more important.

        Returns:
            The saved (or existing duplicate) memory record without the
            ``vector`` field. Duplicates include ``"_dedup": True``.
        """
        ns = self._resolve_namespace(namespace)
        vector = self._embedder.embed_one(content)

        # Dedup check: find nearest neighbour in the same namespace
        try:
            where = f"namespace = '{_sanitize(ns)}'"
            results = (
                self.table.search(vector).where(where).limit(1).select(NON_VECTOR_COLUMNS).to_list()
            )
            if results:
                distance = results[0].get("_distance", float("inf"))
                # For normalised vectors: L2_distance = 2 * (1 - cosine_similarity)
                threshold_distance = 2 * (1 - self._config.dedup_threshold)
                if distance < threshold_distance:
                    existing = self._record_to_dict(results[0])
                    existing["_dedup"] = True
                    return existing
        except Exception:
            pass  # Empty table or first-use; proceed with insert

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
        """Search memories by semantic similarity to a query string.

        Embeds the query, runs an ANN (approximate nearest neighbour) search
        against the table, and returns the top results. Each result includes
        a ``similarity`` field in [0, 1] derived from the L2 distance.

        Access tracking (``access_count`` and ``last_accessed_at``) is updated
        for all returned records.

        Args:
            query: Natural-language search string.
            top_k: Maximum number of results. Defaults to
                ``config.search_limit``.
            type: Restrict results to this memory type.
            tags: Restrict results to records containing all listed tags.
            namespace: Restrict results to this namespace. Defaults to
                ``config.default_namespace``.

        Returns:
            List of matching memory dicts, sorted by descending similarity.
            Each dict contains the 11 user-visible fields plus ``similarity``.
        """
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
            # Convert L2 distance to cosine similarity for normalised vectors
            d["similarity"] = round(1 - distance / 2, 4)
            output.append(d)

        self._update_access([r["id"] for r in output])
        return output

    def get(self, id: str) -> dict | None:
        """Retrieve a memory record by its UUID.

        Updates ``access_count`` and ``last_accessed_at`` on success.

        Args:
            id: The UUID string of the record to fetch.

        Returns:
            The memory dict (11 user-visible fields), or ``None`` if not found.
        """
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
        """Update one or more fields of an existing memory record.

        If ``content`` changes, the record is automatically re-embedded so the
        vector stays in sync with the new text.

        Args:
            id: UUID of the record to update.
            content: New text content. If ``None``, content is unchanged.
            tags: Replacement tag list. If ``None``, tags are unchanged.
            type: New memory type. If ``None``, type is unchanged.
            importance: New importance weight. If ``None``, unchanged.

        Returns:
            The updated memory dict, or ``None`` if the record was not found.
        """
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
        """Delete a memory record by its UUID.

        Args:
            id: UUID of the record to remove.

        Returns:
            ``True`` if a record was deleted, ``False`` if not found.
        """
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
        """List memory records with optional filtering.

        Unlike :meth:`search`, this method does **not** rank by similarity —
        it returns records in storage order up to ``limit``.

        Args:
            type: Restrict to this memory type.
            tags: Restrict to records containing all listed tags.
            namespace: Restrict to this namespace. Defaults to
                ``config.default_namespace``.
            limit: Maximum number of records to return.

        Returns:
            List of memory dicts (11 user-visible fields each).
        """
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
        """Merge clusters of similar memories to reduce redundancy.

        Algorithm:

        1. Fetch up to ``limit`` records (with their vectors) from the namespace.
        2. Compute pairwise cosine similarities using a dot-product matrix
           (efficient because vectors are normalised).
        3. Use a greedy union-find to cluster records whose similarity
           exceeds ``threshold``.
        4. For each cluster of 2+ records:
           - Keep the record with the highest ``importance`` as primary.
           - Concatenate unique content from secondary records, separated by
             ``\\n---\\n``.
           - Union all tags; sum ``access_count`` values.
           - Re-embed the merged content.
           - Delete all cluster members, then re-insert the merged record
             under the primary's UUID.

        Note:
            Pairwise similarity is O(n²). The ``limit`` parameter (default 100)
            keeps this tractable. Use a smaller limit for large namespaces.

        Args:
            namespace: Namespace to consolidate. Defaults to
                ``config.default_namespace``.
            threshold: Minimum cosine similarity to merge two records.
                Should be lower than ``config.dedup_threshold`` (e.g. 0.85
                vs 0.95) so that related-but-not-identical memories merge.
            limit: Maximum number of records to inspect.

        Returns:
            A summary dict with keys ``merged_groups``, ``records_removed``,
            and ``records_remaining``.
        """
        ns = self._resolve_namespace(namespace)
        where = f"namespace = '{_sanitize(ns)}'"

        # Fetch records including vectors for similarity computation
        results = self.table.search().where(where, prefilter=True).limit(limit).to_list()
        if len(results) < 2:
            return {"merged_groups": 0, "records_removed": 0, "records_remaining": len(results)}

        import numpy as np

        vectors = np.array([r["vector"] for r in results])
        # Dot-product = cosine similarity for unit-length vectors
        similarities = vectors @ vectors.T

        # Union-Find with path compression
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

        # Group indices by cluster root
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
            # Primary = highest importance; it keeps its UUID
            members.sort(key=lambda m: m.get("importance", 0), reverse=True)
            primary = members[0]
            secondaries = members[1:]

            # Merge content (skip exact duplicates)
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

            # Delete-then-insert to avoid LanceDB SQL limitations with
            # list-typed columns containing empty arrays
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
        """Increment access counters for a list of record IDs.

        Uses LanceDB's SQL expression update (``access_count + 1``) to
        avoid a read-modify-write race. Failures are silently ignored
        because access tracking is non-critical.

        Args:
            ids: List of UUID strings whose counters should be incremented.
        """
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
