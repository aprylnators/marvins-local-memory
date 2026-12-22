# Changelog

All notable changes to **Marvin's Local Memory Plugin** are documented in this file.

## [2.0.0] - 2026-12-21 (Simpler Legacy Edition — No Deriver)

Preserved on the `v2-legacy` branch as the lighter edition without background atomic observation derivation.

### Added
- **Security-Hardened Model Connector (`scripts/llm_client.py`):** Explicitly opt-in OpenAI-compatible connector supporting local `localhost` servers or `https://` free-tier API providers. Refuses unencrypted remote `http://` calls, blocks redirects when `Authorization` headers are sent, and redacts URLs/keys in error logs.
- **Resilient JSON Recovery:** Strips `<think>` / `<reasoning>` tags, cleans trailing commas, and recovers individual `{...}` cards before falling back to the next provider/model.
- **Safe Dream Watermarks:** Never advances `last_turn_epoch` past an episode whose LLM JSON distillation failed, preventing silent episode drops.
- **Hardened Local Daemon:** Rejects browser `Origin` and `Sec-Fetch-Site` headers and omits absolute OS filesystem paths from HTTP responses.
- **Modern Antigravity Hook Protocol:** `scripts/pre_invocation.py` parses `stdin` JSON, debounces mid-turn tool loops (`invocationNum > 0`), caches static state/dossiers by disk mtime, and emits strict `systemMessage` + `terminationBehavior` JSON within a compact budget.

### Fixed
- **Windows:** Silent background dream execution with `CREATE_NO_WINDOW` and `SW_HIDE` (zero flashing console windows).
- **LanceDB Stability:** Added `_list_tables_safe()` compatibility for newer LanceDB releases, idempotent delete-before-add in `index_text_chunk()`, content-hashed `dream_<ts>_<sha256[:8]>` IDs, and automatic `graph.compact_lance_mirrors()` during compaction.
