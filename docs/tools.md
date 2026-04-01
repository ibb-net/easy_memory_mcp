# MCP Tools Reference

All tools return JSON strings. On error, the JSON contains an `"error"` key.

---

## memory_save

Store a new memory with automatic embedding and deduplication.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `content` | str | *required* | Text to remember |
| `type` | str | `"reference"` | Category: `user` / `feedback` / `project` / `reference` |
| `tags` | list[str] | `[]` | Labels for filtering |
| `namespace` | str | config default | Logical isolation scope |
| `source` | str | `""` | Origin descriptor |
| `importance` | float | `0.5` | Priority weight [0, 1] |

**Returns**

```json
{"status": "saved", "memory": { ...record... }}
// or, if a near-identical record exists:
{"status": "duplicate", "existing": { ...record... }}
```

---

## memory_search

Semantic similarity search — finds memories by meaning.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `query` | str | *required* | Natural-language search string |
| `top_k` | int | config default | Max results |
| `type` | str | `null` | Filter by type |
| `tags` | list[str] | `null` | Filter by tags |
| `namespace` | str | config default | Filter by namespace |

**Returns**

```json
{
  "count": 3,
  "results": [
    { ...record..., "similarity": 0.921 },
    ...
  ]
}
```

---

## memory_get

Retrieve a single record by UUID.

| Parameter | Type | Description |
|---|---|---|
| `id` | str | UUID of the memory |

---

## memory_update

Update one or more fields. If `content` changes, the vector is re-computed.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `id` | str | *required* | UUID to update |
| `content` | str | `null` | New text (re-embeds) |
| `tags` | list[str] | `null` | Replacement tag list |
| `type` | str | `null` | New type |
| `importance` | float | `null` | New importance |

---

## memory_delete

Permanently remove a memory by UUID.

| Parameter | Type | Description |
|---|---|---|
| `id` | str | UUID to delete |

---

## memory_list

List records without semantic ranking (storage order).

| Parameter | Type | Default | Description |
|---|---|---|---|
| `type` | str | `null` | Filter by type |
| `tags` | list[str] | `null` | Filter by tags |
| `namespace` | str | config default | Filter by namespace |
| `limit` | int | `20` | Max records |

---

## memory_consolidate

Merge clusters of similar memories to reduce redundancy.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `namespace` | str | config default | Namespace to consolidate |
| `threshold` | float | `0.85` | Min cosine similarity to merge |
| `limit` | int | `100` | Max records to inspect |

**Returns**

```json
{
  "merged_groups": 3,
  "records_removed": 5,
  "records_remaining": 42
}
```

!!! warning "O(n²) complexity"
    Consolidation computes pairwise similarities. Keep `limit` ≤ 200 for
    reasonable performance.
