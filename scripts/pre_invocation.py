#!/usr/bin/env python3
"""
Cross-platform PreInvocation Working Memory Hook for Antigravity (Sovereign Memory v3.0.0).
1. Uses Antigravity stdin JSON protocol with invocationNum > 0 tool-loop debouncing.
2. Auto-starts memory_daemon.py if port 8765 (or COMPANION_MEMORY_PORT) is not listening.
3. Injects Layer 2A (Live State) + Layer 2B (Working Dossiers) + Layer 2C (Living Peer Cards)
   on Turn 0 or whenever disk mtimes change.
4. Injects per-turn Layer 3A (2-Hop Graph) + Layer 3C (Derived Observations) + Layer 3B (Hybrid LanceDB).
5. Emits strict systemMessage + terminationBehavior JSON within a 44.5 KB budget.
"""

import io
import json
import os
import re
import socket
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from paths import get_daemon_port, get_dossiers_dir, get_graph_path, get_representations_dir, get_state_dir

TRIVIAL_PHRASES = {
    "yes", "no", "ok", "okay", "yeah", "yep", "sure", "sounds good", "cool",
    "thanks", "thank you", "lol", "haha", "mm", "mmm", "hmm", "hi", "hey",
}


def emit(steps: list) -> None:
    print(json.dumps({"injectSteps": steps, "terminationBehavior": ""}, ensure_ascii=False))


def read_hook_stdin() -> dict:
    try:
        if sys.stdin is not None and not sys.stdin.isatty():
            raw = sys.stdin.read()
            if raw and raw.strip():
                data = json.loads(raw)
                if isinstance(data, dict):
                    return data
    except Exception:
        pass
    return {}


def is_port_open(port: int, timeout: float = 0.2) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except Exception:
        return False


def ensure_daemon_running(port: int):
    if is_port_open(port):
        return
    daemon_script = str(SCRIPTS_DIR / "memory_daemon.py")
    py_exe = sys.executable
    kwargs = {"close_fds": True, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if os.name == "nt":
        if py_exe.lower().endswith("python.exe"):
            pw = Path(py_exe).with_name("pythonw.exe")
            if pw.exists():
                py_exe = str(pw)
        kwargs["creationflags"] = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            | getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
        )
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen([py_exe, daemon_script], **kwargs)


def clean_prompt(raw: str) -> str:
    if not raw:
        return ""
    cleaned = re.sub(r"<ADDITIONAL_METADATA>.*?</ADDITIONAL_METADATA>", "", raw, flags=re.DOTALL)
    cleaned = re.sub(r"<SYSTEM_MESSAGE>.*?</SYSTEM_MESSAGE>", "", cleaned, flags=re.DOTALL)
    cleaned = re.sub(r"</?[A-Z_]+>", "", cleaned).strip()
    return cleaned


def extract_latest_user_prompt(transcript_path: Path = None) -> str:
    env_q = os.getenv("COMPANION_MEMORY_QUERY", "").strip()
    if env_q:
        return env_q
    if not transcript_path or not transcript_path.exists():
        brain_dir = Path.home() / ".gemini" / "antigravity" / "brain"
        if not brain_dir.exists():
            return ""
        candidates = list(brain_dir.glob("*/.system_generated/logs/transcript.jsonl"))
        transcript_path = max(candidates, key=lambda p: p.stat().st_mtime) if candidates else None
    if not transcript_path or not transcript_path.exists():
        return ""
    try:
        with open(transcript_path, "rb") as f:
            f.seek(0, 2)
            pos = f.tell()
            while pos > 0:
                read_bytes = min(65536, pos)
                pos -= read_bytes
                f.seek(pos)
                text = f.read(read_bytes).decode("utf-8", errors="ignore")
                for line in reversed(text.splitlines()):
                    try:
                        data = json.loads(line)
                        if data.get("type") == "USER_INPUT":
                            return clean_prompt(data.get("content", ""))
                    except Exception:
                        continue
    except Exception:
        pass
    return ""


def compute_static_fingerprint() -> str:
    parts = []
    for folder in (get_dossiers_dir(), get_representations_dir()):
        if folder.exists():
            for fp in sorted(folder.glob("*.md")):
                try:
                    parts.append(f"{fp.name}:{int(fp.stat().st_mtime)}")
                except Exception:
                    pass
    gf = get_graph_path()
    if gf.exists():
        try:
            parts.append(f"graph:{int(gf.stat().st_mtime)}")
        except Exception:
            pass
    return "|".join(parts)


def get_stamp_file(hook_in: dict) -> Path:
    art_dir = hook_in.get("artifactDirectoryPath")
    if art_dir:
        scratch = Path(art_dir) / "scratch"
        scratch.mkdir(parents=True, exist_ok=True)
        return scratch / ".memory_hook_state.json"
    convo_id = re.sub(r"[^a-zA-Z0-9_-]+", "", str(hook_in.get("conversationId") or "default"))
    state_dir = get_state_dir()
    state_dir.mkdir(parents=True, exist_ok=True)
    return state_dir / f".hook_state_{convo_id}.json"


def fetch_deep_recall(query: str, port: int, timeout: float = 6.0) -> dict:
    clean_q = query.strip()
    is_trivial = len(clean_q) < 4 or clean_q.lower() in TRIVIAL_PHRASES
    try:
        q_param = "" if is_trivial else clean_q[:1200]
        params = urllib.parse.urlencode({"query": q_param, "limit": 8, "hops": 2})
        url = f"http://127.0.0.1:{port}/api/memory/deep_recall?{params}"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            data["_is_trivial"] = is_trivial
            return data
    except Exception as e:
        return {"_error": str(e), "_is_trivial": is_trivial}


def fallback_disk_state_dashboard() -> str:
    graph_file = get_graph_path()
    if not graph_file.exists():
        return ""
    try:
        raw = json.loads(graph_file.read_text(encoding="utf-8"))
        nodes = raw.get("nodes", {})
        if not nodes:
            return ""
        lines = ["### [Layer 2A: Live State & Project Registry (Disk Fallback)]"]
        for nid, n in nodes.items():
            if n.get("status") == "archived":
                continue
            phase = n.get("current_phase", "Active")
            summary = n.get("current_state_summary", "")
            nxt = n.get("next_step", "")
            nxt_str = f" | **Next:** *{nxt}*" if nxt else ""
            lines.append(f"- **{n.get('name', nid)}** (`{nid}`) — **Phase:** `{phase}`: {summary}{nxt_str}")
        return "\n".join(lines)
    except Exception:
        return ""


def read_markdown_dir(folder: Path, max_obs_lines: int = 0) -> str:
    if not folder.exists():
        return ""
    sections = []
    for file_path in sorted(folder.glob("*.md")):
        try:
            content = file_path.read_text(encoding="utf-8").strip()
            if not content:
                continue
            if max_obs_lines > 0:
                kept = []
                obs_count = 0
                for line in content.splitlines():
                    if line.startswith("- **["):
                        if obs_count >= max_obs_lines:
                            continue
                        obs_count += 1
                    kept.append(line)
                content = "\n".join(kept).strip()
            sections.append(content)
        except Exception:
            continue
    return "\n\n---\n\n".join(sections)


def main():
    try:
        hook_in = read_hook_stdin()
        if int(hook_in.get("invocationNum", 0) or 0) > 0:
            emit([])
            return

        port = get_daemon_port()
        ensure_daemon_running(port)

        t_path = Path(hook_in["transcriptPath"]) if hook_in.get("transcriptPath") else None
        latest_prompt = clean_prompt(str(hook_in.get("lastUserInput") or ""))
        if not latest_prompt:
            latest_prompt = extract_latest_user_prompt(t_path)

        recall_data = fetch_deep_recall(latest_prompt, port=port)

        fingerprint = compute_static_fingerprint()
        stamp_file = get_stamp_file(hook_in)
        prev_fp = ""
        if stamp_file.exists():
            try:
                prev_fp = json.loads(stamp_file.read_text(encoding="utf-8")).get("fingerprint", "")
            except Exception:
                prev_fp = ""
        need_static = (fingerprint != prev_fp) or not prev_fp

        def _build_static(max_r: int) -> list:
            sp = []
            sd = recall_data.get("state_dashboard") or fallback_disk_state_dashboard()
            if sd:
                sp.append(sd)
            dossiers_md = read_markdown_dir(get_dossiers_dir())
            if dossiers_md:
                sp.append("### [Layer 2B: Living Working Memory Dossiers]\n\n" + dossiers_md)
            repr_md = read_markdown_dir(get_representations_dir(), max_obs_lines=max_r)
            if repr_md:
                sp.append("### [Layer 2C: Living Peer Representations]\n\n" + repr_md)
            return sp

        static_parts = []
        if need_static:
            static_parts = _build_static(max_r=5)
            try:
                stamp_file.write_text(json.dumps({"fingerprint": fingerprint}), encoding="utf-8")
            except Exception:
                pass

        dynamic_sections = []
        subgraph_md = (recall_data.get("subgraph") or {}).get("subgraph_markdown", "")
        obs_hits = recall_data.get("observations", [])
        hits = recall_data.get("results", [])

        if subgraph_md:
            dynamic_sections.append(
                "### [Layer 3A: Associative Property Graph Recall (Bi-Temporal 2-Hop Subgraph)]\n"
                f"{subgraph_md}"
            )
        if obs_hits:
            obs_lines = []
            for o in obs_hits:
                prem = f' *(Evidence: "{o["verbatim_premise"][:140]}")*' if o.get("verbatim_premise") else ""
                obs_lines.append(
                    f"- **[{o.get('observation_type', 'fact').upper()} | {o.get('subject_peer', '')} | {int(float(o.get('score', 0.0))*100)}%]** "
                    f"{o.get('claim', '')}{prem}"
                )
            dynamic_sections.append("### [Layer 3C: Atomic Derived Observations]\n\n" + "\n".join(obs_lines))
        if hits:
            hit_lines = []
            for h in hits:
                text = h.get("text", "").strip()
                category = h.get("category", "memory").upper()
                date_iso = h.get("date_iso", "")
                score_pct = int(float(h.get("score", 0.0)) * 100)
                date_tag = f" | {date_iso}" if date_iso else ""
                hit_lines.append(f"- **[{category}{date_tag} | {score_pct}%]** {text}")
            dynamic_sections.append(
                "### [Layer 3B: Deep Episodic Recall (Recency-Calibrated & Deduplicated LanceDB)]\n"
                + "\n\n".join(hit_lines)
            )
        elif recall_data.get("_error") and not recall_data.get("_is_trivial", False):
            dynamic_sections.append(
                "### ⚠️ [MEMORY LAYER WARNING: Layer 3B Deep Episodic Recall Degraded]\n"
                f"Pre-invocation recall encountered an error (`{recall_data['_error']}`). "
                "Run `python scripts/query_memory.py --diagnose` to verify the memory daemon."
            )

        parts = static_parts + dynamic_sections
        if not parts:
            emit([])
            return

        payload_text = "\n\n---\n\n".join(parts)
        if need_static and len(payload_text.encode("utf-8")) > 44500:
            for max_r in (3, 2, 1):
                static_parts = _build_static(max_r=max_r)
                payload_text = "\n\n---\n\n".join(static_parts + dynamic_sections)
                if len(payload_text.encode("utf-8")) <= 44500:
                    break
        if len(payload_text.encode("utf-8")) > 44500:
            payload_text = payload_text.encode("utf-8")[:44000].decode("utf-8", errors="ignore")

        emit([{"systemMessage": {"systemMessage": payload_text}}])
    except Exception:
        emit([])


if __name__ == "__main__":
    main()
