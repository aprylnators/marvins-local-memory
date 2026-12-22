#!/usr/bin/env python3
"""
Background Cognitive Dream Consolidation for Marvin's Local Memory Plugin (v3.0.0).
Extracts recent dialogue/notes (from memory/inbox/*.md, or opted-in Antigravity transcripts),
chunks episodes safely, calls any localhost or OpenAI-compatible endpoint via llm_client.py
(or local CLI pipe), indexes content-hashed cards into LanceDB, and runs incremental derivation.
"""

import hashlib
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from llm_client import call_llm_json_array
from memory_engine import LanceMemoryEngine
from paths import get_dreams_dir, get_inbox_dir, get_state_dir

DREAM_SYSTEM_INSTRUCTION = """You are a Cognitive Synthesis Engine performing offline memory consolidation.
Analyse the chronological session notes below and extract durable, high-value memory cards:
1. User Preferences & Habits
2. Project Decisions, Milestones & Architecture
3. Health, Routine, or Personal Context explicitly shared by the user
4. Explicit Boundaries or Workflow Corrections

Format output strictly as a raw JSON array (no markdown fences):
[
  {
    "category": "preference" | "project" | "wellness" | "knowledge" | "boundary",
    "headline": "Short clear concept title",
    "narrative": "2-4 sentence grounded summary capturing why this matters long-term.",
    "importance": 1 to 10 integer
  }
]
If nothing durable and novel appears, return [].
"""


class DreamEngine:
    def __init__(self, cli_cmd: Optional[str] = None):
        self.cli_cmd = cli_cmd
        self.state_file = get_state_dir() / "last_dream_state.json"

    def load_last_epoch(self) -> float:
        if self.state_file.exists():
            try:
                return float(json.loads(self.state_file.read_text(encoding="utf-8")).get("last_turn_epoch", 0.0))
            except Exception:
                pass
        return 0.0

    def save_last_epoch(self, epoch: float, cards_created: int):
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "last_turn_epoch": epoch,
            "last_dream_iso": datetime.fromtimestamp(epoch).isoformat() if epoch > 0 else "NEVER",
            "completed_at": datetime.now().isoformat(),
            "cards_created": cards_created,
        }
        self.state_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def collect_recent_turns(
        self,
        min_epoch: float = 0.0,
        include_global_transcripts: Optional[bool] = None,
    ) -> List[Dict[str, Any]]:
        turns: List[Dict[str, Any]] = []
        scan_global = (
            include_global_transcripts is True
            or (
                include_global_transcripts is None
                and os.getenv("COMPANION_DREAM_SCAN_GLOBAL_TRANSCRIPTS", "").strip().lower() in ("1", "true", "yes")
            )
        )

        brain_dir = Path.home() / ".gemini" / "antigravity" / "brain"
        if scan_global and brain_dir.exists():
            for log_file in brain_dir.glob("*/.system_generated/logs/transcript.jsonl"):
                try:
                    with open(log_file, "r", encoding="utf-8") as f:
                        for line in f:
                            if not line.strip():
                                continue
                            try:
                                obj = json.loads(line)
                            except Exception:
                                continue
                            t_time = obj.get("created_at", "")
                            if not t_time:
                                continue
                            try:
                                dt = datetime.fromisoformat(t_time.replace("Z", "+00:00"))
                                epoch = dt.timestamp()
                            except Exception:
                                epoch = 0.0
                            if epoch <= min_epoch:
                                continue
                            t_type = obj.get("type")
                            t_source = obj.get("source")
                            content = obj.get("content", "")
                            if t_type == "USER_INPUT" and t_source == "USER_EXPLICIT":
                                clean = re.sub(r"<ADDITIONAL_METADATA>.*?</ADDITIONAL_METADATA>", "", content, flags=re.DOTALL)
                                clean = re.sub(r"<SYSTEM_MESSAGE>.*?</SYSTEM_MESSAGE>", "", clean, flags=re.DOTALL)
                                clean = re.sub(r"</?[A-Z_]+>", "", clean).strip()
                                if len(clean) > 3:
                                    turns.append({"epoch": epoch, "iso": dt.strftime("%Y-%m-%d %H:%M"), "speaker": "User", "text": clean, "source": log_file.parent.parent.parent.name[:8]})
                            elif t_type in ("PLANNER_RESPONSE", "EXECUTOR_RESPONSE", "MODEL_RESPONSE", "ASSISTANT_RESPONSE") and t_source == "MODEL" and content.strip():
                                clean = re.sub(r"<thinking>.*?</thinking>", "", content, flags=re.DOTALL).strip()
                                if len(clean) > 5:
                                    turns.append({"epoch": epoch, "iso": dt.strftime("%Y-%m-%d %H:%M"), "speaker": "Companion", "text": clean[:1500], "source": log_file.parent.parent.parent.name[:8]})
                except Exception:
                    continue

        inbox = get_inbox_dir()
        if inbox.exists():
            for md_file in sorted(inbox.glob("*.md")):
                mtime = md_file.stat().st_mtime
                if mtime <= min_epoch:
                    continue
                txt = md_file.read_text(encoding="utf-8", errors="ignore").strip()
                if txt:
                    turns.append({
                        "epoch": mtime,
                        "iso": datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M"),
                        "speaker": f"Note({md_file.name})",
                        "text": txt[:6000],
                        "source": md_file.name,
                    })

        turns.sort(key=lambda x: x["epoch"])
        return turns

    def group_episodes(self, turns: List[Dict[str, Any]], max_chars: int = 9000) -> List[List[Dict[str, Any]]]:
        episodes: List[List[Dict[str, Any]]] = []
        cur: List[Dict[str, Any]] = []
        cur_chars = 0
        last_epoch = turns[0]["epoch"] if turns else 0.0
        for t in turns:
            t_len = len(t["text"])
            if cur and (t["epoch"] - last_epoch > 7200 or cur_chars + t_len > max_chars or len(cur) >= 24):
                episodes.append(cur)
                cur = []
                cur_chars = 0
            cur.append(t)
            cur_chars += t_len
            last_epoch = t["epoch"]
        if cur:
            episodes.append(cur)
        return episodes

    def distill_episode(self, episode: List[Dict[str, Any]], allow_auto_agy: bool = True) -> Optional[List[Dict[str, Any]]]:
        if not episode:
            return []
        dialogue = "\n\n".join(f"[{t['iso']}] {t['speaker']}: {t['text']}" for t in episode)
        user_msg = (
            f"### Session Window ({episode[0]['iso']} -> {episode[-1]['iso']}):\n"
            f"{dialogue}\n\n"
            "Output ONLY the raw JSON array (or [] if none)."
        )
        parsed = call_llm_json_array(
            DREAM_SYSTEM_INSTRUCTION,
            user_msg,
            temperature=0.2,
            timeout=120,
            cli_cmd=self.cli_cmd,
            allow_auto_agy=allow_auto_agy,
        )
        if parsed is None:
            return None
        valid: List[Dict[str, Any]] = []
        for c in parsed:
            if not isinstance(c, dict):
                continue
            if not str(c.get("headline") or "").strip() or not str(c.get("narrative") or "").strip():
                continue
            c["timestamp"] = episode[-1]["epoch"]
            valid.append(c)
        return valid

    def run_consolidation(
        self,
        engine: LanceMemoryEngine,
        since_epoch: Optional[float] = None,
        retention_days: int = 14,
        include_global_transcripts: Optional[bool] = None,
    ) -> Dict[str, Any]:
        min_ep = self.load_last_epoch() if since_epoch is None else since_epoch
        turns = self.collect_recent_turns(
            min_epoch=min_ep,
            include_global_transcripts=include_global_transcripts,
        )
        if not turns:
            return {"turns": 0, "cards": 0, "failed_episodes": 0, "journal": None}

        episodes = self.group_episodes(turns)
        all_cards: List[Dict[str, Any]] = []
        safe_epoch = min_ep
        watermark_blocked = False
        failed_episodes = 0

        for ep in episodes:
            cards = self.distill_episode(ep)
            if cards is None:
                failed_episodes += 1
                watermark_blocked = True
                continue
            for card in cards:
                cat = str(card.get("category", "knowledge")).lower()
                headline = str(card.get("headline", "Memory Insight")).strip()
                narrative = str(card.get("narrative", "")).strip()
                formatted = f"[{cat.upper()} | {headline}]\n{narrative}"
                digest = hashlib.sha256(formatted.encode("utf-8")).hexdigest()[:8]
                cid = f"dream_{int(card['timestamp'])}_{digest}"
                engine.index_text_chunk(
                    chunk_id=cid,
                    text=formatted,
                    category=cat,
                    source="dream_engine",
                    metadata={"headline": headline, "importance": card.get("importance", 5)},
                )
                all_cards.append(card)
            if not watermark_blocked:
                safe_epoch = max(safe_epoch, ep[-1]["epoch"])

        dreams_dir = get_dreams_dir()
        dreams_dir.mkdir(parents=True, exist_ok=True)
        date_str = datetime.now().strftime("%Y-%m-%d")
        journal_path = dreams_dir / f"dream_{date_str}.md"
        lines = [f"# Dream Consolidation Journal — {date_str}", ""]
        if not all_cards:
            lines.append(
                f"*Processed {len(turns)} recent turns across {len(episodes)} episodes "
                f"(0 cards emitted; {failed_episodes} failed episodes held for retry).*"
            )
        else:
            for i, c in enumerate(all_cards, 1):
                lines.append(f"### {i}. [{str(c.get('category', 'note')).upper()}] {c.get('headline', '')}")
                lines.append(c.get("narrative", ""))
                lines.append("")
        journal_path.write_text("\n".join(lines), encoding="utf-8")

        now = time.time()
        for old in dreams_dir.glob("dream_*.md"):
            if now - old.stat().st_mtime > retention_days * 86400:
                old.unlink(missing_ok=True)

        if safe_epoch > min_ep:
            self.save_last_epoch(safe_epoch, len(all_cards))
        if hasattr(engine, "deriver"):
            engine.deriver.run_incremental_derivation(
                min_new_turns=1,
                max_episodes=5,
                include_global_transcripts=include_global_transcripts,
                allow_auto_agy=True,
            )
        if all_cards:
            engine.compact_table()
            engine.create_fts_index(replace=True)
        return {
            "turns": len(turns),
            "cards": len(all_cards),
            "failed_episodes": failed_episodes,
            "journal": str(journal_path),
        }
