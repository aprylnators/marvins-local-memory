# Changelog

All notable changes to **Marvin's Local Memory Plugin** are documented in this file.

## [3.0.0] - 2026-12-21 (Sovereign Memory v3)

### Added
- **Atomic Observation Deriver (`scripts/deriver_engine.py`):** Bi-temporal `derived_observations` table with semantic (cosine `>= 0.86`) + lexical (Jaccard `>= 0.55`) automatic duplicate supersession, ephemeral single-day filtering, and automatic compaction after writes.
- **Living Peer Representation Cards (`memory/representations/`):** Auto-refreshed `peer_user.md`, `peer_companion.md`, and optional `peer_circle.md` anchored to the live property graph.
- **Dialectic Query (`dialectic_query` / `--dialectic`):** Fast premise-chain retrieval combining derived observations, 2-hop graph context, and verbatim supporting records, with optional LLM synthesis (`--synthesize`).
- **Verbatim Moment Reader (`revisit_moment` / `--revisit`):** Reads `±window` chronological turns directly from untouched archives (`memory/archives/*.json`, `memory/inbox/*.md`, or opted-in session transcripts) with strict symlink containment checks.
- **Lossless Deduplication (`scripts/deduplicate.py` / `--dedup`):** Conversation-safe dedup and primary-key collision re-keying with automatic pre-dedup JSONL backups in `memory/backups/` and hard lossless assertions.
- **Security-Hardened Model Connector (`scripts/llm_client.py`):** Opt-in OpenAI-compatible connector supporting local `localhost` servers or `https://` free-tier API providers. Refuses unencrypted remote `http://` calls, blocks redirects when `Authorization` headers are sent, redacts URLs/keys in error logs, strips reasoning tags, repairs trailing commas and per-object JSON, and holds watermarks safely.
- **Expanded MCP Suite (8 Tools) & Hardened Local Daemon:** Added `dialectic_query`, `revisit_moment`, and `record_observation` tools. Daemon rejects `Origin` and `Sec-Fetch-Site` browser headers, omits absolute OS paths from HTTP responses, and defaults background idle derivation to opt-in (`0`).
- **Smart Turn-0 Hook (`scripts/pre_invocation.py`):** Debounces `invocationNum > 0` tool loops, fingerprints `dossiers/`, `representations/`, and `property_graph.json` by disk mtime, and injects live state, dossiers, peer cards, graph context, observations, and episodic recall within a compact progressive budget.

### Notes
- Looking for a simpler setup without background observation derivation? **[v2.0.0 — Simpler Legacy Edition](https://github.com/aprylnators/marvins-local-memory/releases/tag/v2.0.0)** remains available on the `v2-legacy` branch.

## [2.0.0] - 2026-12-21 (Simpler Legacy Edition — No Deriver)
- Added security-hardened `scripts/llm_client.py`, resilient JSON recovery, safe dream watermarks, hardened local daemon headers & path redaction, modern Antigravity stdin hook debouncing, silent Windows execution (`CREATE_NO_WINDOW`), LanceDB `list_tables()` compatibility, and mirror compaction.

## [1.0.0] - 2026-11-18
- Initial open-source release with Bi-Temporal Property Graph, Markdown Dossiers, LanceDB hybrid recall, warm HTTP daemon, and 5 MCP tools.
