---
name: marvins-local-memory
description: Gives AI companions and coding agents persistent long-term memory that grows across sessions, recalls past chats and preferences fast, and runs 100% locally with zero Docker or required API keys via LanceDB, a Bi-Temporal Property Graph, warm local daemon, and cross-harness MCP tools.
---

# Marvin's Local Memory Plugin (v2.0.0 Legacy)

A portable, container-free local memory architecture built for AI agents on Windows, macOS, and Linux:

1. **Bi-Temporal Property Graph:** Tracks live projects, phases, habits, wellness, preferences, and boundaries in `memory/graph/property_graph.json`, automatically retiring superseded phases (`active=False`).
2. **Living Working Memory Dossiers:** Curated human-readable markdown summaries in `memory/dossiers/*.md`.
3. **Episodic Bedrock:** Local 384d FastEmbed + LanceDB hybrid (vector + BM25) archive in `memory/lancedb/` with self-healing manifest refresh (`checkout_latest()` + auto-reopen).

## Available MCP Tools (Claude Code, Cursor, Codex, Windsurf, OpenClaw, Antigravity)
- `deep_recall(query, limit=8, hops=2, include_historical=False)` — Unified State Dashboard + 2-hop graph subgraph + Top-K episodic LanceDB recall.
- `search_memory(query, limit=8, category=None, mode="hybrid")` — Hybrid vector + BM25 search over indexed notes and conversations.
- `get_state()` — Full Live State Dashboard and graph stats.
- `set_state(entity_id, operation="UPDATE", name=None, category=None, phase=None, summary=None, next_step=None)` — Instant deterministic state transition.
- `memory_health()` — Local daemon health, record count, and active entity stats.

## CLI Reference (`scripts/query_memory.py`)
```sh
# 1. Unified Deep Recall
python scripts/query_memory.py "your search query"

# 2. Live State Dashboard
python scripts/query_memory.py --state

# 3. Record a Mid-Chat State Transition
python scripts/query_memory.py --set-state "project:myapp" --op UPDATE --name "My App" --entity-cat project --phase "Beta Testing" --summary "Deployed locally" --next "Write tests"

# 4. Index Markdown / Text Notes
python scripts/query_memory.py --index ./notes --category knowledge

# 5. Compact LanceDB & Verify Health
python scripts/query_memory.py --compact
python scripts/query_memory.py --diagnose

# 6. Optional Background Dream Consolidation
python scripts/query_memory.py --dream
```

## Optional Environment Variables
- `COMPANION_MEMORY_DIR` — Override memory storage folder (defaults to `./memory`).
- `COMPANION_MEMORY_PORT` — Override local daemon port.
- `COMPANION_LLM_BASE_URL` / `COMPANION_LLM_MODEL` / `COMPANION_LLM_API_KEY` — Optional `localhost` or `https://` OpenAI-compatible model endpoint for `--dream`.
- `COMPANION_DREAM_CMD` — Optional local CLI command for Dream Consolidation.
- `COMPANION_DREAM_SCAN_GLOBAL_TRANSCRIPTS` — Set to `1` to opt into scanning Antigravity session transcripts from your user profile during `--dream`.
