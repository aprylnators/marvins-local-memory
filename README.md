# Marvin's Local Memory Plugin — v2.0.0 (Simpler Legacy Edition)

> **Looking for the full Sovereign Memory v3 edition?**
> Version **v3.0.0** on the `main` branch adds the Honcho-style Atomic Observation Deriver, Living Peer Representation cards, Dialectic Query, Verbatim Moment Reader, and lossless deduplication.
> This **`v2.0.0`** branch/release is preserved as the **simpler, lighter 3-tier edition (no observation deriver)** for setups that only want hybrid search, live chapter tracking, plain-text dossiers, and optional dream consolidation.

Give your AI companion or coding agent a **real long-term memory that grows with you**. It remembers past chats, bridges the gap between sessions, and delivers snappy local recall — **100% private on your own machine**, with **no Docker containers and zero required API keys**.

Works natively in **Google Antigravity** (Desktop, IDE, CLI & Mobile Remote Control) and connects universally to **Claude Code, Cursor, Codex, Windsurf, and OpenClaw** on Windows, macOS, and Linux.

---

## 5-Minute Quickstart

```bash
python scripts/setup.py
```

This installs the Python dependencies (`lancedb`, `fastembed`, `pyarrow`, `aiohttp`), creates your `memory/` folder, starts the background daemon on `http://127.0.0.1:8765`, and prints the MCP config snippet for your client.

---

## Connecting a Localhost Model or Your Preferred Free API (Dream Consolidation)

Background Dream Consolidation (`python scripts/query_memory.py --dream`) uses a universal OpenAI-compatible HTTP client (`scripts/llm_client.py`) plus an optional local CLI pipe (`COMPANION_DREAM_CMD`):

- **Recommended — Localhost (100% offline, zero API keys):** Run **Ollama**, **LM Studio**, **llama.cpp**, or any OpenAI-compatible local server. Defaults straight to `http://127.0.0.1:11434/v1` (`qwen2.5:7b`).
- **Preferred Free-Tier Provider:** Point `COMPANION_LLM_BASE_URL`, `COMPANION_LLM_MODEL`, and `COMPANION_LLM_API_KEY` at any free-tier OpenAI-compatible provider you prefer. *(In our own daily setup, we use free-tier models via OpenRouter with a localhost fallback.)*

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `COMPANION_MEMORY_DIR` | `./memory` | Directory for all memory storage folders |
| `COMPANION_MEMORY_PORT` | `8765` | Localhost port for the warm HTTP daemon (`127.0.0.1`) |
| `COMPANION_LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | Any localhost or OpenAI-compatible API base URL |
| `COMPANION_LLM_MODEL` | `qwen2.5:7b` | Primary model name for Dream Consolidation |
| `COMPANION_LLM_API_KEY` | *(empty)* | Optional API key (not needed for localhost servers) |
| `COMPANION_LLM_FALLBACK_MODELS` | *(empty)* | Comma-separated backup model names on the same base URL |
| `COMPANION_LLM_FALLBACK_BASE_URL` | *(empty)* | Optional second base URL (e.g. localhost fallback) |
| `COMPANION_LLM_FALLBACK_MODEL` | *(empty)* | Model name for the second base URL |
| `COMPANION_LLM_FALLBACK_API_KEY` | *(empty)* | Optional API key for the second base URL |
| `COMPANION_LLM_FREE_ONLY` | `0` | Set to `1` to enforce `:free` model suffixes on non-localhost URLs |
| `COMPANION_DREAM_CMD` | *(auto-detect `agy`)* | Optional local CLI command (reads prompt from `stdin`, silent on Windows) |
| `COMPANION_DREAM_SCAN_GLOBAL_TRANSCRIPTS` | `0` | Set to `1` to also scan `~/.gemini/antigravity/brain` transcripts during `--dream` |

---

## Included MCP Tools (5 Tools)
- `deep_recall`, `search_memory`, `get_state`, `set_state`, `memory_health`

See **[MIGRATION_GUIDE.md](MIGRATION_GUIDE.md)** to import memories and chat logs from ChatGPT, Claude, Gemini, Character.AI, Kindroid, or Replika.
