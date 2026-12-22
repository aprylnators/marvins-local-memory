# -*- coding: utf-8 -*-
"""
Conversation-Safe Lossless Deduplication & Compaction for Marvin's Local Memory Plugin (v3.0.0).
1. Automatically writes a timestamped UTF-8 JSONL safety backup into memory/backups/ before mutating.
2. Preserves 100% of distinct (id, source, text) triples in category == "conversation".
3. Collapses exact (category, source, text) clones in non-conversation categories, keeping extra IDs
   in metadata_json.merged_ids.
4. Re-keys colliding primary IDs deterministically while preserving legacy_id in metadata_json.
5. Asserts 100% unique_texts preservation and 100% unique primary keys BEFORE overwriting.
"""

import hashlib
import json
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict

import pyarrow as pa

from paths import get_backups_dir


def _safe_meta(raw: str) -> dict:
    if not raw or not str(raw).strip():
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {"raw_meta": parsed}
    except Exception:
        return {"raw_meta": raw}


def _pick_earliest(rows: list) -> dict:
    def key_fn(r):
        ts = float(r.get("timestamp") or 0.0)
        return (0 if ts > 0 else 1, ts)
    return min(rows, key=key_fn)


def run_lossless_dedup(engine) -> Dict[str, Any]:
    """Run conversation-safe lossless deduplication against engine.table."""
    engine._refresh_table(force_reopen=True)
    arr = engine.table.to_arrow()
    if arr.num_rows == 0:
        return {"status": "empty", "before_rows": 0, "after_rows": 0, "rekeyed": 0}

    cols = arr.column_names
    col_data = {c: arr.column(c).to_pylist() for c in cols}
    all_rows = [{c: col_data[c][i] for c in cols} for i in range(arr.num_rows)]

    # 1. Pre-dedup JSONL backup
    backups_dir = get_backups_dir()
    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = backups_dir / f"companion_memory_pre_dedup_{stamp}.jsonl"
    with open(backup_file, "w", encoding="utf-8") as bf:
        for r in all_rows:
            bf.write(json.dumps({k: v for k, v in r.items() if k != "vector"}, ensure_ascii=False) + "\n")

    baseline_unique_texts = set((r.get("text") or "").strip() for r in all_rows)
    baseline_conv_triples = set(
        (r["id"], r["source"], (r.get("text") or "").strip())
        for r in all_rows
        if r.get("category") == "conversation"
    )

    conv_groups = defaultdict(list)
    other_groups = defaultdict(list)

    for r in all_rows:
        norm_text = (r.get("text") or "").strip()
        r["text"] = norm_text
        if r.get("category") == "conversation":
            conv_groups[(r["id"], r["source"], norm_text)].append(r)
        else:
            other_groups[(r.get("category", "note"), r.get("source", ""), norm_text)].append(r)

    kept_rows = []
    for _, grp in conv_groups.items():
        kept_rows.append(_pick_earliest(grp))

    for _, grp in other_groups.items():
        winner = dict(_pick_earliest(grp))
        distinct_ids = sorted(set(x["id"] for x in grp if x["id"] != winner["id"]))
        if distinct_ids:
            meta = _safe_meta(winner.get("metadata_json", "{}"))
            meta["merged_ids"] = distinct_ids
            winner["metadata_json"] = json.dumps(meta, ensure_ascii=False)
        kept_rows.append(winner)

    id_counts = defaultdict(int)
    for r in kept_rows:
        id_counts[r["id"]] += 1

    seen_ids = set()
    final_rows = []
    rekeyed = 0
    for r in kept_rows:
        row = dict(r)
        orig_id = row["id"]
        if id_counts[orig_id] > 1 or orig_id in seen_ids:
            digest = hashlib.sha256(f"{row['source']}|{row['text']}".encode("utf-8")).hexdigest()[:8]
            new_id = f"{orig_id}_{digest}"
            while new_id in seen_ids:
                digest = hashlib.sha256((new_id + row["text"]).encode("utf-8")).hexdigest()[:8]
                new_id = f"{orig_id}_{digest}"
            meta = _safe_meta(row.get("metadata_json", "{}"))
            meta["legacy_id"] = orig_id
            row["metadata_json"] = json.dumps(meta, ensure_ascii=False)
            row["id"] = new_id
            rekeyed += 1
        seen_ids.add(row["id"])
        final_rows.append(row)

    # Hard lossless assertions
    after_unique_texts = set(r["text"].strip() for r in final_rows)
    after_conv_triples = set(
        (r["id"], r["source"], r["text"].strip())
        for r in final_rows
        if r.get("category") == "conversation"
    )
    assert after_unique_texts == baseline_unique_texts, "Text loss detected; aborting overwrite."
    assert len(seen_ids) == len(final_rows), "Primary key collision detected; aborting overwrite."
    assert after_conv_triples == baseline_conv_triples, "Conversation turn loss detected; aborting overwrite."

    schema = pa.schema([
        pa.field("id", pa.string()),
        pa.field("vector", pa.list_(pa.float32(), engine.embedding_dim)),
        pa.field("text", pa.string()),
        pa.field("category", pa.string()),
        pa.field("source", pa.string()),
        pa.field("timestamp", pa.float64()),
        pa.field("metadata_json", pa.string()),
    ])

    engine.table = engine.db.create_table("companion_memory", data=final_rows, schema=schema, mode="overwrite")
    engine.create_fts_index(replace=True)
    engine.table.optimize(cleanup_older_than=timedelta(seconds=0), delete_unverified=True)
    if hasattr(engine, "graph") and hasattr(engine.graph, "compact_lance_mirrors"):
        engine.graph.compact_lance_mirrors()
    if hasattr(engine, "deriver"):
        engine.deriver.compact()

    return {
        "status": "ok",
        "before_rows": len(all_rows),
        "after_rows": len(final_rows),
        "rekeyed": rekeyed,
        "unique_texts": len(after_unique_texts),
        "backup_file": str(backup_file),
    }
