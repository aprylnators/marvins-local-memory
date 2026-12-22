# Marvin's Local Memory Plugin — v3.0.0 (Sovereign Memory v3)

Give your AI companion or coding agent a **living long-term memory that grows with you**. It remembers past chats, tracks active chapters, builds grounded peer representation cards, answers dialectic premise-chain questions, and lets you revisit historical moments verbatim — **100% private on your own machine**, with **no Docker containers and zero required API keys**.

Works natively in **Google Antigravity** (Desktop, IDE, CLI & Mobile Remote Control) and connects universally to **Claude Code, Cursor, Codex, Windsurf, and OpenClaw** on Windows, macOS, and Linux.

> **Prefer a simpler, lighter setup?**
> Our **[v2.0.0 — Simpler Legacy Edition (No Deriver)](https://github.com/aprylnators/marvins-local-memory/releases/tag/v2.0.0)** keeps just the core stack (Bi-Temporal Property Graph + Markdown Dossiers + LanceDB Hybrid Search + Dream Consolidation) without background observation derivation.

---

## 5-Minute Beginner Quickstart

### 1. Run One-Command Setup
From inside `marvins-local-memory/`:

```bash
python scripts/setup.py
```

This installs the lightweight Python packages (`lancedb`, `fastembed`, `pyarrow`, and `aiohttp`), creates your `memory/` folder, starts the private local helper on your computer, and prints ready-to-paste connection instructions.

### 2. Connect to Your AI Chat App
- **Google Antigravity (Recommended):** Drop `marvins-local-memory/` into your Antigravity plugins folder (`<YOUR_PLUGINS_FOLDER>`) and enable it in **Customisations**. Automatic turn-by-turn recall, rules, skills, and all **8 MCP tools** wire up automatically.
- **Claude Code, Cursor, Codex, Windsurf, or OpenClaw:** Paste the MCP configuration snippet printed by `python scripts/setup.py` into your app's MCP settings.

### 3. Fill In Your Profile Notes (or Bring Old Chats Home)
Open `memory/dossiers/user_profile.md` in any text editor to jot down who you are and what matters to you — or follow our **[Companion Migration Guide (`MIGRATION_GUIDE.md`)](MIGRATION_GUIDE.md)** to import saved memories and favourite chats from ChatGPT, Claude, Gemini, Character.AI, Kindroid, or Replika.

Everything works right away with **no API keys and no extra model setup required**.

---

## What's New in v3.0.0 (Sovereign Memory v3)

- **Atomic Observation Deriver (`derived_observations`):** Quietly distils durable preferences, workflows, boundaries, and facts into concise bi-temporal claims with automatic semantic + lexical duplicate supersession (no near-duplicate bloat).
- **Living Peer Representation Cards (`memory/representations/`):** Auto-compiles readable Markdown portraits (`peer_user.md`, `peer_companion.md`, and optional `peer_circle.md` for extra peers) anchored straight to your live graph.
- **Dialectic Query (`dialectic_query`):** Fast premise-chain retrieval combining atomic observations, 2-hop graph context, and verbatim supporting records — with optional local or API synthesis.
- **Verbatim Moment Reader (`revisit_moment`):** Pulls `±N` chronological turns around any historical moment directly from untouched archives (`memory/archives/*.json`, `memory/inbox/*.md`, or opted-in session transcripts).
- **Lossless Deduplication (`--dedup`):** Conversation-safe dedup & primary-key collision re-keying with automatic pre-dedup JSONL backups into `memory/backups/`.
- **Security-Hardened Universal Model Connector (`scripts/llm_client.py`):** Explicitly opt-in OpenAI-compatible connector supporting local model apps on `localhost` or free-tier HTTPS API providers. Refuses unencrypted `http://` to remote hosts, blocks redirects carrying API keys, strips `<think>` tags, repairs malformed JSON per object, holds watermarks safely on errors, and never leaks URLs or keys in logs.
- **Smart Turn-0 Antigravity Hook:** Debounces mid-turn tool loops, caches static context by file mtime, and stays cleanly inside a compact context budget.

---

## Optional: Connecting a Local Model or Free-Tier API

Core memory, search, state tracking, and MCP tools work immediately with **no external model configured**. When you want to run optional **Observation Derivation** or **Dream Consolidation**, configure `scripts/llm_client.py` via environment variables:

- **Recommended — Local Model App (100% offline & private, zero API keys):** Run a local OpenAI-compatible model server (such as Ollama, LM Studio, llama.cpp, or vLLM) on `localhost` and point `COMPANION_LLM_BASE_URL` and `COMPANION_LLM_MODEL` at it.
- **Or Your Preferred Free-Tier HTTPS Provider:** Set `COMPANION_LLM_BASE_URL` (must use `https://` for remote hosts), `COMPANION_LLM_MODEL`, and `COMPANION_LLM_API_KEY`. Set `COMPANION_LLM_FREE_ONLY=1` for a strict `:free` model-suffix guardrail on remote endpoints.
- *Transparency note:* In our own daily setup, we use free-tier models via **OpenRouter** paired with a **local** fallback so background reflection costs nothing and never stalls offline.

### Example: Local Model Server (No API Key Needed)
```bash
COMPANION_LLM_BASE_URL=http://localhost:<PORT>/v1
COMPANION_LLM_MODEL=your-local-model-name
```

### Example: Preferred Free-Tier HTTPS API + Local Fallback
```bash
COMPANION_LLM_BASE_URL=https://your-preferred-provider.example/v1
COMPANION_LLM_MODEL=your-free-model-id:free
COMPANION_LLM_API_KEY=your_api_key_here
COMPANION_LLM_FREE_ONLY=1
COMPANION_LLM_FALLBACK_BASE_URL=http://localhost:<PORT>/v1
COMPANION_LLM_FALLBACK_MODEL=your-local-model-name
```

### Security Highlights
- **Loopback-only daemon:** Strictly binds to your local machine, enforces `Host` allowlisting, rejects browser `Origin` and `Sec-Fetch-Site` headers (blocking cross-site browser requests and probes), and omits absolute OS filesystem paths from HTTP responses.
- **Safe API key transport:** `llm_client.py` enforces `https://` for all remote hosts (`http://` is permitted strictly for `localhost` / loopback), blocks redirects whenever an `Authorization` header is present, and redacts URLs and error payloads from logs.
- **Opt-in background derivation:** Idle background derivation defaults to **off** (`COMPANION_ENABLE_IDLE_DERIVER=0`) until you explicitly enable it.
- **Symlink containment:** Archive and inbox reads verify files resolve inside their configured memory folders.

### Environment Variables
| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `COMPANION_MEMORY_DIR` | `./memory` | Explicit directory for all memory folders |
| `COMPANION_MEMORY_PORT` | *(configured local port)* | Override the local daemon port if needed |
| `COMPANION_PEERS` | *(empty)* | Optional comma-separated extra peer IDs (defaults to `person:user,person:companion` plus any `person:`/`peer:` nodes in the graph) |
| `COMPANION_ENABLE_IDLE_DERIVER` | `0` | Set to `1` to opt into background idle derivation inside the daemon |
| `COMPANION_LLM_BASE_URL` | *(empty)* | Optional `localhost` or `https://` OpenAI-compatible API base URL |
| `COMPANION_LLM_MODEL` | *(empty)* | Primary model name for Deriver & Dream Consolidation |
| `COMPANION_LLM_API_KEY` | *(empty)* | Optional API key (never needed for local servers) |
| `COMPANION_LLM_FALLBACK_MODELS` | *(empty)* | Comma-separated backup models on the same base URL |
| `COMPANION_LLM_FALLBACK_BASE_URL` | *(empty)* | Optional second base URL (e.g. local fallback) |
| `COMPANION_LLM_FALLBACK_MODEL` | *(empty)* | Model name for the second base URL |
| `COMPANION_LLM_FALLBACK_API_KEY` | *(empty)* | Optional API key for the second base URL |
| `COMPANION_LLM_FREE_ONLY` | `0` | Set to `1` to enforce `:free` model suffixes on remote URLs |
| `COMPANION_DREAM_CMD` | *(empty)* | Optional local CLI pipe fallback (reads prompt from `stdin`) |
| `COMPANION_DREAM_SCAN_GLOBAL_TRANSCRIPTS` | `0` | Set to `1` to opt into scanning Antigravity session transcripts from your user profile |

---

## Folder Structure (`memory/`)

```text
memory/
├── lancedb/          # Hybrid vector + BM25 archive + derived_observations
├── graph/            # Bi-Temporal Property Graph (property_graph.json)
├── dossiers/         # Editable plain-text "always remember" sheets
├── representations/  # Living Peer Cards (peer_user.md, peer_companion.md, optional peer_circle.md)
├── archives/         # Untouched JSON chat exports for verbatim revisit_moment lookups
├── backups/          # Automatic pre-dedup UTF-8 JSONL safety snapshots
├── dreams/           # Rolling 14-day dream consolidation journals
├── inbox/            # Drop .md notes or session logs here for --dream / --derive
└── state/            # Incremental high-water-mark trackers
```

---

## 8 Universal MCP Tools
1. `deep_recall` — Live state dashboard + 2-hop graph context + derived observations + LanceDB episodic matches.
2. `dialectic_query` — Premise-chain packet across observations, graph, and verbatim records (optional synthesis).
3. `revisit_moment` — Verbatim `±window` turns from `memory/archives/`, `memory/inbox/`, or opted-in transcripts.
4. `search_memory` — Hybrid vector + BM25 search over indexed notes and conversations.
5. `get_state` — Live State Dashboard and property graph stats.
6. `set_state` — Deterministic `ADD` / `UPDATE` / `DELETE` / `NOOP` transition in the Bi-Temporal Graph.
7. `record_observation` — Upsert an atomic peer observation (with automatic supersession) and refresh Living Peer Cards.
8. `memory_health` — Local daemon health, record count, graph counts, and observation counts.

---

## CLI Quick Reference

```bash
python scripts/query_memory.py --diagnose
python scripts/query_memory.py --stats
python scripts/query_memory.py "API refactor decisions"
python scripts/query_memory.py "workflow preferences" --dialectic
python scripts/query_memory.py --revisit session_01 --window 8
python scripts/query_memory.py --derive
python scripts/query_memory.py --dream
python scripts/query_memory.py --dedup
python scripts/query_memory.py --compact
```
