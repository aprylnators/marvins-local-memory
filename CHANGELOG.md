# Changelog

All notable changes to **Marvin's Local Memory Plugin** are documented in this file.

## [2.0.0] - 2026-12-21 (Simpler Legacy Edition — No Deriver)

Preserved on the `v2-legacy` branch as the lighter 3-tier edition without background atomic observation derivation.

### Added
- **Universal Localhost / OpenAI-Compatible LLM Connector (`scripts/llm_client.py`):** Works with any localhost server (`Ollama`, `LM Studio`, `llama.cpp`, `vLLM`) or any OpenAI-compatible provider via `COMPANION_LLM_BASE_URL`, `COMPANION_LLM_MODEL`, and optional `COMPANION_LLM_API_KEY`, plus optional fallback chains and `COMPANION_LLM_FREE_ONLY=1`.
- **Resilient JSON Recovery:** Strips `<think>` / `<reasoning>` tags, cleans trailing commas, and recovers individual `{...}` cards before falling back to the next provider/model.
- **Safe Dream Watermarks:** Never advances `last_turn_epoch` past an episode whose LLM JSON distillation failed, preventing silent episode drops.
- **Modern Antigravity Hook Protocol:** `scripts/pre_invocation.py` now parses `stdin` JSON, debounces mid-turn tool loops (`invocationNum > 0`), caches static Layer `2A`/`2B` injection by disk mtime, and emits strict `systemMessage` + `terminationBehavior` JSON within a 44.5 KB budget.

### Fixed
- **Windows:** Silent background dream execution with `CREATE_NO_WINDOW` (`0x08000000`) and `SW_HIDE` (zero flashing console windows).
- **LanceDB Stability:** Added `_list_tables_safe()` compatibility for newer LanceDB releases, idempotent delete-before-add in `index_text_chunk()`, content-hashed `dream_<ts>_<sha256[:8]>` IDs, and automatic `graph.compact_lance_mirrors()` during compaction.
