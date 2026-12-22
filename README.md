# Marvin's Local Memory Plugin — v2.0.0 (Simpler Legacy Edition)

> **Looking for the full Sovereign Memory v3 edition?**
> Version **v3.0.0** on the `main` branch adds the Atomic Observation Deriver, Living Peer Representation cards, Dialectic Query, Verbatim Moment Reader, and lossless deduplication.
> This **`v2.0.0`** branch/release is preserved as the **simpler, lighter edition (no observation deriver)** for setups that only want hybrid search, live chapter tracking, plain-text dossiers, and optional dream consolidation.

Give your AI companion or coding agent a **real long-term memory that grows with you**. It remembers past chats, bridges the gap between sessions, and delivers snappy local recall — **100% private on your own machine**, with **no Docker containers and zero required API keys**.

Works natively in **Google Antigravity** (Desktop, IDE, CLI & Mobile Remote Control) and connects universally to **Claude Code, Cursor, Codex, Windsurf, and OpenClaw** on Windows, macOS, and Linux.

---

## 5-Minute Beginner Quickstart

### 1. Run One-Command Setup
```bash
python scripts/setup.py
```

This installs the lightweight Python packages (`lancedb`, `fastembed`, `pyarrow`, `aiohttp`), creates your `memory/` folder, starts the private local helper on your computer, and prints ready-to-paste connection instructions.

### 2. Connect to Your AI Chat App
- **Google Antigravity (Recommended):** Drop `marvins-local-memory/` into your Antigravity plugins folder (`<YOUR_PLUGINS_FOLDER>`) and enable it in **Customisations**.
- **Claude Code, Cursor, Codex, Windsurf, or OpenClaw:** Paste the MCP snippet printed by setup into your app's MCP settings.

### 3. Fill In Your Profile Notes (or Migrate Old Chats)
Open `memory/dossiers/user_profile.md` in any text editor — or follow **[MIGRATION_GUIDE.md](MIGRATION_GUIDE.md)** to import memories and chat logs from ChatGPT, Claude, Gemini, Character.AI, Kindroid, or Replika. Everything works right away with **no API keys required**.

---

## Optional: Connecting a Local Model or Free-Tier HTTPS API (Dream Consolidation)

Core memory works immediately with zero extra model setup. When you want to run optional **Dream Consolidation** (`python scripts/query_memory.py --dream`), configure `scripts/llm_client.py` (security-hardened: enforces `https://` for remote hosts, allows `http://` strictly for `localhost`, blocks redirects with API keys, and redacts URLs/keys in error logs):

- **Recommended — Local Model Server (100% offline, zero API keys):** Run a local OpenAI-compatible model server (such as Ollama, LM Studio, llama.cpp, or vLLM) on `localhost` and set `COMPANION_LLM_BASE_URL=http://localhost:<PORT>/v1` and `COMPANION_LLM_MODEL=your-local-model-name`.
- **Preferred Free-Tier HTTPS Provider:** Point `COMPANION_LLM_BASE_URL` (must be `https://`), `COMPANION_LLM_MODEL`, and `COMPANION_LLM_API_KEY` at any free-tier OpenAI-compatible provider you prefer. *(In our own daily setup, we use free-tier models via OpenRouter with a local fallback.)*

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `COMPANION_MEMORY_DIR` | `./memory` | Directory for all memory storage folders |
| `COMPANION_MEMORY_PORT` | *(configured local port)* | Override the local daemon port if needed |
| `COMPANION_LLM_BASE_URL` | *(empty)* | Optional `localhost` or `https://` OpenAI-compatible API base URL |
| `COMPANION_LLM_MODEL` | *(empty)* | Primary model name for Dream Consolidation |
| `COMPANION_LLM_API_KEY` | *(empty)* | Optional API key (never needed for local servers) |
| `COMPANION_LLM_FALLBACK_MODELS` | *(empty)* | Comma-separated backup model names on the same base URL |
| `COMPANION_LLM_FALLBACK_BASE_URL` | *(empty)* | Optional second base URL (e.g. local fallback) |
| `COMPANION_LLM_FALLBACK_MODEL` | *(empty)* | Model name for the second base URL |
| `COMPANION_LLM_FALLBACK_API_KEY` | *(empty)* | Optional API key for the second base URL |
| `COMPANION_LLM_FREE_ONLY` | `0` | Set to `1` to enforce `:free` model suffixes on remote URLs |
| `COMPANION_DREAM_CMD` | *(empty)* | Optional local CLI command (reads prompt from `stdin`, silent on Windows) |
| `COMPANION_DREAM_SCAN_GLOBAL_TRANSCRIPTS` | `0` | Set to `1` to opt into scanning Antigravity session transcripts from your user profile |

---

## Included MCP Tools (5 Tools)
- `deep_recall`, `search_memory`, `get_state`, `set_state`, `memory_health`

See **[MIGRATION_GUIDE.md](MIGRATION_GUIDE.md)** to import memories and chat logs from ChatGPT, Claude, Gemini, Character.AI, Kindroid, or Replika.
