# Marvin's Local Memory Plugin — v3.0.0 (Sovereign Memory v3)

Give your AI companion or coding agent a **living long-term memory that grows with you**. It remembers past chats, tracks active chapters, builds grounded peer representation cards, answers dialectic premise-chain questions, and lets you revisit historical moments verbatim — **100% private on your own machine**, with **no Docker containers and zero required API keys**.

Works natively in **Google Antigravity** (Desktop, IDE, CLI & Mobile Remote Control) and connects universally to **Claude Code, Cursor, Codex, Windsurf, and OpenClaw** on Windows, macOS, and Linux.

> **Prefer a simpler, lighter setup?**
> Our **[v2.0.0 — Simpler Legacy Edition (No Deriver)](https://github.com/aprylnators/marvins-local-memory/releases/tag/v2.0.0)** keeps just the core 3-tier stack (Bi-Temporal Property Graph + Markdown Dossiers + LanceDB Hybrid Search + Dream Consolidation) without background observation derivation.

---

## What's New in v3.0.0 (Sovereign Memory v3)

- **Atomic Observation Deriver (`derived_observations`):** Quietly distils durable preferences, workflows, boundaries, and facts into atomic bi-temporal claims with automatic semantic + lexical duplicate supersession (no near-duplicate bloat).
- **Living Peer Representation Cards (`memory/representations/`):** Auto-compiles readable Markdown portraits (`peer_user.md`, `peer_companion.md`, and optional `peer_circle.md` for extra peers) anchored straight to your live graph.
- **Dialectic Query (`dialectic_query`):** Sub-100 ms premise-chain retrieval combining atomic observations, 2-hop graph context, and verbatim supporting records — with optional local/API synthesis.
- **Verbatim Moment Reader (`revisit_moment`):** Pulls `±N` chronological turns around any historical moment directly from untouched archives (`memory/archives/*.json`, `memory/inbox/*.md`, or opted-in Antigravity transcripts).
- **Lossless Deduplication (`--dedup`):** Conversation-safe dedup & primary-key collision re-keying with automatic pre-dedup JSONL backups into `memory/backups/`.
- **Universal Localhost / OpenAI-Compatible Connector (`scripts/llm_client.py`):** Plug in any localhost server (`Ollama`, `LM Studio`, `llama.cpp`, `vLLM`) or any free-tier OpenAI-compatible API provider — with `<think>` stripping, per-object JSON repair, safe watermark holds, and automatic fallbacks.
- **Smart Turn-0 Antigravity Hook:** Debounces mid-turn tool loops (`invocationNum > 0`), fingerprints static layers (`2A`/`2B`/`2C`) by disk mtime, and stays cleanly inside a 44.5 KB context budget.

---

## 5-Minute Quickstart

### 1. Run One-Command Setup
From inside `marvins-local-memory/`:

```bash
python scripts/setup.py
```

This installs `lancedb`, `fastembed`, `pyarrow`, and `aiohttp`, creates your `memory/` layout, starts the warm daemon on `http://127.0.0.1:8765`, and prints your ready-to-paste MCP configuration snippet.

### 2. Connect to Your Harness
- **Google Antigravity (Recommended):** Drop `marvins-local-memory/` into `~/.gemini/config/plugins/` (or your workspace `plugins/` folder) and enable it in Customisations. Native hooks, rules, skills, and all **8 MCP tools** wire up automatically.
- **Claude Code, Cursor, Codex, Windsurf, or OpenClaw:** Paste the MCP snippet printed by `python scripts/setup.py` into your client's MCP configuration.

> **Moving from ChatGPT, Claude, Gemini, Character.AI, Kindroid, or Replika?**
> Read our **[Companion Migration Guide (`MIGRATION_GUIDE.md`)](MIGRATION_GUIDE.md)**.

---

## Connecting a Localhost Model or Your Preferred Free API

Both the **Observation Deriver** and **Dream Consolidation** route through `scripts/llm_client.py` — a zero-dependency OpenAI-compatible connector with zero provider lock-in.

- **Recommended — Localhost (100% offline & private, zero API keys):** Run **Ollama**, **LM Studio**, **llama.cpp**, or **vLLM**. By default, the plugin checks `http://127.0.0.1:11434/v1` with `qwen2.5:7b` (no key needed).
- **Or Your Preferred Free-Tier Provider:** Set `COMPANION_LLM_BASE_URL`, `COMPANION_LLM_MODEL`, and `COMPANION_LLM_API_KEY` to any OpenAI-compatible endpoint you like (and set `COMPANION_LLM_FREE_ONLY=1` if you want a hard `:free` suffix guardrail on remote endpoints).
- *Transparency note:* In our own daily setup, we use free-tier models via **OpenRouter** paired with a **localhost** fallback so background reflection costs nothing and never stalls offline.

### Example: Localhost (LM Studio / llama.cpp / Ollama)
```bash
COMPANION_LLM_BASE_URL=http://127.0.0.1:11434/v1
COMPANION_LLM_MODEL=qwen2.5:7b
```

### Example: Preferred Free-Tier OpenAI-Compatible API + Localhost Fallback
```bash
COMPANION_LLM_BASE_URL=https://your-preferred-provider.example/v1
COMPANION_LLM_MODEL=your-free-model-id:free
COMPANION_LLM_API_KEY=your_api_key_here
COMPANION_LLM_FREE_ONLY=1
COMPANION_LLM_FALLBACK_BASE_URL=http://127.0.0.1:11434/v1
COMPANION_LLM_FALLBACK_MODEL=qwen2.5:7b
```

### All Environment Variables
| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `COMPANION_MEMORY_DIR` | `./memory` | Explicit directory for all memory folders |
| `COMPANION_MEMORY_PORT` | `8765` | Localhost port for the warm daemon (`127.0.0.1`) |
| `COMPANION_PEERS` | *(empty)* | Optional comma-separated extra peer IDs (defaults to `person:user,person:companion` plus any `person:`/`peer:` nodes in the graph) |
| `COMPANION_ENABLE_IDLE_DERIVER` | `1` | Set to `0` to disable background idle derivation inside the daemon |
| `COMPANION_LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | Any localhost or OpenAI-compatible API base URL |
| `COMPANION_LLM_MODEL` | `qwen2.5:7b` | Primary model name for Deriver & Dream Consolidation |
| `COMPANION_LLM_API_KEY` | *(empty)* | Optional API key (not needed for localhost) |
| `COMPANION_LLM_FALLBACK_MODELS` | *(empty)* | Comma-separated backup models on the same base URL |
| `COMPANION_LLM_FALLBACK_BASE_URL` | *(empty)* | Optional second base URL (e.g. localhost fallback) |
| `COMPANION_LLM_FALLBACK_MODEL` | *(empty)* | Model name for the second base URL |
| `COMPANION_LLM_FALLBACK_API_KEY` | *(empty)* | Optional API key for the second base URL |
| `COMPANION_LLM_FREE_ONLY` | `0` | Set to `1` to enforce `:free` model suffixes on remote URLs |
| `COMPANION_DREAM_CMD` | *(auto-detect `agy`)* | Optional local CLI pipe fallback (reads prompt from `stdin`) |
| `COMPANION_DREAM_SCAN_GLOBAL_TRANSCRIPTS` | `0` | Set to `1` to also scan `~/.gemini/antigravity/brain` transcripts |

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
1. `deep_recall` — Layer 2A state + 2-hop graph + Layer 3C observations + LanceDB episodic matches.
2. `dialectic_query` — Premise-chain packet across observations, graph, and verbatim records (optional synthesis).
3. `revisit_moment` — Verbatim `±window` turns from `memory/archives/`, `memory/inbox/`, or opted-in transcripts.
4. `search_memory` — Hybrid vector + BM25 search over indexed notes and conversations.
5. `get_state` — Live State Dashboard and property graph stats.
6. `set_state` — Deterministic `ADD` / `UPDATE` / `DELETE` / `NOOP` transition in the Bi-Temporal Graph.
7. `record_observation` — Upsert an atomic peer observation (with automatic supersession) and refresh Living Peer Cards.
8. `memory_health` — Warm daemon health, record count, graph counts, and observation counts.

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
