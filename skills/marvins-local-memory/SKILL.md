---
name: marvins-local-memory
description: Sovereign Memory v3 — gives AI companions and coding agents persistent long-term memory with Bi-Temporal Property Graph, Living Peer Representation cards, Atomic Observation Deriver, Dialectic Query, Verbatim Moment Reader, Lossless Deduplication, and flexible localhost or preferred free-API support.
---

# Marvin's Local Memory Plugin (v3.0.0)

A portable, container-free Sovereign Memory v3 architecture for Windows, macOS, and Linux:

1. **Layer 2A (Bi-Temporal Property Graph):** Live entities, phases, and habits in `memory/graph/property_graph.json`, retiring superseded phases (`active=False`).
2. **Layer 2B (Living Working Memory Dossiers):** Plain-text markdown sheets in `memory/dossiers/*.md`.
3. **Layer 2C (Living Peer Representations):** Auto-compiled peer cards (`peer_user.md`, `peer_companion.md`, optional `peer_circle.md`) in `memory/representations/*.md`.
4. **Layer 3 (Episodic Bedrock & Derived Observations):**
   - Hybrid 384d FastEmbed + LanceDB search (`memory/lancedb/`).
   - Atomic `derived_observations` with semantic/lexical supersession & `<100ms` dialectic retrieval.
   - Untouched raw archive lookups via `revisit_moment` (`memory/archives/*.json`, `memory/inbox/*.md`).

## 8 Universal MCP Tools
- `deep_recall(query, limit=8, hops=2, include_historical=False)`
- `dialectic_query(query, subject_peer="", limit=10, include_superseded=False, synthesize=False)`
- `revisit_moment(source_or_id="", query="", window=8)`
- `search_memory(query, limit=8, category=None, mode="hybrid")`
- `get_state()`
- `set_state(entity_id, operation="UPDATE", name=None, category=None, phase=None, summary=None, next_step=None)`
- `record_observation(subject_peer, claim, observation_type="fact", verbatim_premise="", salience=7, supersedes_claim="")`
- `memory_health()`

## CLI Reference (`scripts/query_memory.py`)
```sh
python scripts/query_memory.py --diagnose
python scripts/query_memory.py --stats
python scripts/query_memory.py "your search query"
python scripts/query_memory.py "your question" --dialectic
python scripts/query_memory.py --revisit session_01 --window 8
python scripts/query_memory.py --set-state "project:myapp" --op UPDATE --phase "Beta" --summary "Deployed locally" --next "Run tests"
python scripts/query_memory.py --index ./notes --category knowledge
python scripts/query_memory.py --derive
python scripts/query_memory.py --dream
python scripts/query_memory.py --dedup
python scripts/query_memory.py --compact
```

## Model Connection (Localhost or Preferred Free API)
Set `COMPANION_LLM_BASE_URL`, `COMPANION_LLM_MODEL`, and optional `COMPANION_LLM_API_KEY` (defaults to localhost `http://127.0.0.1:11434/v1` with `qwen2.5:7b` — zero API keys needed). Set `COMPANION_LLM_FREE_ONLY=1` to enforce `:free` suffixes on remote endpoints.
