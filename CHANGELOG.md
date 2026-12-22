# Changelog

All notable changes to **Marvin's Local Memory Plugin** are documented in this file.

## [3.0.0] - 2026-12-21 (Sovereign Memory v3)

### Added
- **Atomic Observation Deriver (`scripts/deriver_engine.py`):** Bi-temporal `derived_observations` table with semantic (cosine `>= 0.86`) + lexical (Jaccard `>= 0.55`) automatic duplicate supersession, ephemeral single-day filtering, and automatic compaction after writes.
- **Living Peer Representation Cards (`memory/representations/`):** Auto-refreshed `peer_user.md`, `peer_companion.md`, and optional `peer_circle.md` anchored to the live property graph.
- **Dialectic Query (`dialectic_query` / `--dialectic`):** Sub-100 ms premise-chain retrieval combining derived observations, 2-hop graph context, and verbatim supporting records, with optional LLM synthesis (`--synthesize`).
- **Verbatim Moment Reader (`revisit_moment` / `--revisit`):** Reads `±window` chronological turns directly from untouched archives (`memory/archives/*.json`, `memory/inbox/*.md`, or opted-in Antigravity transcripts).
- **Lossless Deduplication (`scripts/deduplicate.py` / `--dedup`):** Conversation-safe dedup and primary-key collision re-keying with automatic pre-dedup JSONL backups in `memory/backups/` and hard lossless assertions.
- **Universal Localhost / OpenAI-Compatible Connector (`scripts/llm_client.py`):** Works with any localhost server (`Ollama`, `LM Studio`, `llama.cpp`, `vLLM`) or any preferred free-tier OpenAI-compatible provider, with reasoning-tag stripping, trailing-comma repair, per-object `{...}` JSON recovery, and safe watermark holds.
- **Expanded MCP Suite (8 Tools) & Daemon Endpoints:** Added `dialectic_query`, `revisit_moment`, and `record_observation` MCP tools plus `/api/memory/dialectic`, `/api/memory/revisit`, `/api/memory/observations`, and `/api/memory/stats`.
- **Smart Turn-0 Hook (`scripts/pre_invocation.py`):** Debounces `invocationNum > 0` tool loops, fingerprints `dossiers/`, `representations/`, and `property_graph.json` by disk mtime, and injects Layers `2A/2B/2C` + `3A/3C/3B` within a 44.5 KB progressive budget.

### Notes
- Looking for a simpler setup without background observation derivation? **[v2.0.0 — Simpler Legacy Edition](https://github.com/aprylnators/marvins-local-memory/releases/tag/v2.0.0)** remains available on the `v2-legacy` branch.

## [2.0.0] - 2026-12-21 (Simpler Legacy Edition — No Deriver)
- Added `scripts/llm_client.py`, resilient JSON recovery, safe dream watermarks, modern Antigravity stdin hook debouncing, silent Windows execution (`CREATE_NO_WINDOW`), LanceDB `list_tables()` compatibility, and mirror compaction.

## [1.0.0] - 2026-11-18
- Initial open-source release with Bi-Temporal Property Graph, Markdown Dossiers, LanceDB hybrid recall, warm HTTP daemon, and 5 MCP tools.
