# -*- coding: utf-8 -*-
"""
Sovereign Memory v3.0.0 — Atomic Observation Deriver, Living Peer Cards,
Dialectic Query & Verbatim Moment Reader.

100% private and local-first: uses any localhost OpenAI-compatible server
(Ollama, LM Studio, llama.cpp) or preferred free-tier API via scripts/llm_client.py.
"""

import hashlib
import json
import math
import os
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

import pyarrow as pa

from llm_client import call_llm_json_array, call_llm_text
from paths import (
    get_archives_dir,
    get_inbox_dir,
    get_representations_dir,
    get_state_dir,
)

ALLOWED_OBS_TYPES = {
    "preference",
    "fact",
    "boundary",
    "emotional_pattern",
    "workflow",
    "project_shift",
    "self_growth",
    "inside_joke",
}

DEFAULT_PEERS = ("person:user", "person:companion")
_SAFE_OBS_ID_RE = re.compile(r"^[a-zA-Z0-9_:-]{1,128}$")


def _list_tables_safe(db) -> List[str]:
    if hasattr(db, "list_tables"):
        res = db.list_tables()
        if hasattr(res, "tables"):
            return list(res.tables)
        return list(res)
    return list(db.table_names())


def _ts_to_iso(ts: Optional[float]) -> str:
    if not ts or ts <= 0:
        return ""
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def _cosine_sim(v1: List[float], v2: List[float]) -> float:
    if not v1 or not v2 or len(v1) != len(v2):
        return 0.0
    dot = sum(a * b for a, b in zip(v1, v2))
    n1 = math.sqrt(sum(a * a for a in v1))
    n2 = math.sqrt(sum(b * b for b in v2))
    if n1 == 0.0 or n2 == 0.0:
        return 0.0
    return dot / (n1 * n2)


def _claim_tokens(text: str) -> Set[str]:
    return set(re.findall(r"[a-z0-9]{4,}", (text or "").lower()))


def _jaccard_overlap(tokens_a: Set[str], tokens_b: Set[str]) -> float:
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def _build_deriver_prompt(allowed_peers: List[str]) -> str:
    peer_list = " | ".join(allowed_peers)
    return f"""You are the Atomic Observation Deriver for a local AI companion memory system.
Analyse the dialogue excerpt below and extract ONLY durable, high-signal, concrete atomic observations
(1 crisp sentence each) about the known peers: {peer_list}.

Return ONLY a raw JSON array of objects matching this exact schema (no markdown fences, no commentary):
[
  {{
    "subject_peer": "<one of: {peer_list}>",
    "observation_type": "<one of: preference | fact | boundary | emotional_pattern | workflow | project_shift | self_growth | inside_joke>",
    "claim": "<single crisp factual sentence — avoid vague fluff>",
    "verbatim_premise": "<short verbatim quote supporting the claim>",
    "confidence": "<float 0.5-1.0 calibrated to evidence strength>",
    "salience": "<int 1-10 calibrated to long-term usefulness>",
    "supersedes_claim": "<if this clearly replaces an older claim from the existing list, quote/summarise it; otherwise empty string>"
  }}
]
Strict Guidelines:
- SKIP single-day or transient plans, moods, or statuses (e.g. "wants to edit a video today", "is tired tonight").
- SKIP routine greetings or vague affirmations.
- Attribute each observation strictly to the peer confirmed in verbatim_premise; never misattribute one peer's tools or habits to another.
- Do NOT invent new subject_peer or observation_type values.
- If nothing durable and novel appears, return [].
"""


class DeriverEngine:
    """Atomic observation deriver, living peer card compiler, dialectic retriever, and verbatim moment reader."""

    def __init__(
        self,
        lancedb_conn=None,
        embed_fn: Optional[Callable[[List[str]], List[List[float]]]] = None,
        embedding_dim: int = 384,
        graph=None,
        memory_search_fn: Optional[Callable[..., List[Dict[str, Any]]]] = None,
    ):
        self.db = lancedb_conn
        self.embed_fn = embed_fn
        self.embedding_dim = embedding_dim
        self.graph = graph
        self.memory_search_fn = memory_search_fn
        self.state_file = get_state_dir() / "last_deriver_state.json"
        self.lock_file = get_state_dir() / ".deriver_lock"
        self.table = None
        if self.db is not None:
            self._init_table()

    def _allowed_peers(self) -> List[str]:
        peers = set(DEFAULT_PEERS)
        env_peers = os.getenv("COMPANION_PEERS", "").strip()
        if env_peers:
            for p in env_peers.split(","):
                clean = p.strip().lower()
                if clean:
                    peers.add(clean)
        if self.graph is not None:
            for nid, node in self.graph.nodes.items():
                if nid.startswith(("person:", "peer:")) or node.get("category") == "person":
                    peers.add(nid.lower())
        return sorted(peers)

    def _init_table(self) -> None:
        schema = pa.schema([
            pa.field("id", pa.string()),
            pa.field("vector", pa.list_(pa.float32(), self.embedding_dim)),
            pa.field("observer_peer", pa.string()),
            pa.field("subject_peer", pa.string()),
            pa.field("observation_type", pa.string()),
            pa.field("claim", pa.string()),
            pa.field("verbatim_premise", pa.string()),
            pa.field("source_session", pa.string()),
            pa.field("confidence", pa.float32()),
            pa.field("salience", pa.int32()),
            pa.field("valid_at", pa.float64()),
            pa.field("invalid_at", pa.float64()),
            pa.field("active", pa.bool_()),
            pa.field("superseded_by", pa.string()),
        ])
        if "derived_observations" not in _list_tables_safe(self.db):
            self.table = self.db.create_table("derived_observations", schema=schema)
        else:
            self.table = self.db.open_table("derived_observations")

    def _refresh_table(self) -> None:
        if self.table is None:
            return
        try:
            if hasattr(self.table, "checkout_latest"):
                self.table.checkout_latest()
            else:
                self.table = self.db.open_table("derived_observations")
        except Exception:
            self.table = self.db.open_table("derived_observations")

    def _embed_one(self, text: str) -> List[float]:
        if self.embed_fn is not None and text.strip():
            try:
                return [float(x) for x in self.embed_fn([text.strip()])[0]]
            except Exception:
                pass
        return [0.0] * self.embedding_dim

    @staticmethod
    def make_observation_id(subject_peer: str, observation_type: str, claim: str) -> str:
        norm = re.sub(r"\s+", " ", claim.strip().lower())
        raw = f"{subject_peer.strip().lower()}|{observation_type.strip().lower()}|{norm}"
        return f"obs_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:12]}"

    def _load_all_rows(self) -> List[Dict[str, Any]]:
        if self.table is None:
            return []
        self._refresh_table()
        arr = self.table.to_arrow()
        if arr.num_rows == 0:
            return []
        cols = arr.column_names
        data = {c: arr.column(c).to_pylist() for c in cols}
        return [{c: data[c][i] for c in cols} for i in range(arr.num_rows)]

    def upsert_observation(
        self,
        subject_peer: str,
        claim: str,
        observation_type: str = "fact",
        verbatim_premise: str = "",
        source_session: str = "manual",
        confidence: float = 0.9,
        salience: int = 7,
        observer_peer: str = "person:companion",
        valid_at: Optional[float] = None,
        supersedes_claim: str = "",
        supersedes_id: str = "",
    ) -> Dict[str, Any]:
        """Idempotently upsert an atomic observation with explicit and semantic/lexical supersession."""
        if self.table is None:
            return {"status": "unavailable"}

        clean_claim = re.sub(r"\s+", " ", claim.strip())
        if not clean_claim:
            return {"status": "empty_claim"}

        subj = subject_peer.strip().lower() or "person:user"
        otype = observation_type.strip().lower() or "fact"
        if otype not in ALLOWED_OBS_TYPES:
            otype = "fact"
        obs_id = self.make_observation_id(subj, otype, clean_claim)
        now = float(valid_at or time.time())
        conf = max(0.0, min(1.0, float(confidence)))
        sal = max(1, min(10, int(salience)))
        vec = self._embed_one(f"{subj} [{otype}] {clean_claim} | {verbatim_premise}")

        self._refresh_table()
        existing_rows = self._load_all_rows()
        retired_ids: List[str] = []

        sup_norm = re.sub(r"\s+", " ", (supersedes_claim or "").strip().lower())
        sup_tokens = set(re.findall(r"[a-z0-9]{3,}", sup_norm))
        new_toks = _claim_tokens(clean_claim)

        for row in existing_rows:
            if not row.get("active", True) or row.get("id") == obs_id or row.get("subject_peer") != subj:
                continue
            match_id = supersedes_id and row.get("id") == supersedes_id
            row_norm = row.get("claim", "").lower()
            row_tokens = set(re.findall(r"[a-z0-9]{3,}", row_norm))
            overlap = len(sup_tokens & row_tokens) / max(1, len(sup_tokens)) if sup_tokens else 0.0
            explicit_match = match_id or (sup_norm and (sup_norm in row_norm or overlap >= 0.6))
            sim_match = False
            if not explicit_match and row.get("vector") and any(vec):
                if _cosine_sim(vec, row.get("vector", [])) >= 0.86 or _jaccard_overlap(new_toks, _claim_tokens(row.get("claim", ""))) >= 0.55:
                    sim_match = True
            if explicit_match or sim_match:
                rid = row["id"]
                if _SAFE_OBS_ID_RE.match(rid):
                    self.table.delete(f"id = '{rid}'")
                row["active"] = False
                row["invalid_at"] = now
                row["superseded_by"] = obs_id
                self.table.add([row])
                retired_ids.append(rid)
                if sim_match:
                    conf = max(conf, float(row.get("confidence", 0.0)))
                    sal = max(sal, int(row.get("salience", 1)))

        existing = next((r for r in existing_rows if r.get("id") == obs_id), None)
        if _SAFE_OBS_ID_RE.match(obs_id):
            try:
                self.table.delete(f"id = '{obs_id}'")
            except Exception:
                pass

        record = {
            "id": obs_id,
            "vector": vec,
            "observer_peer": observer_peer.strip().lower(),
            "subject_peer": subj,
            "observation_type": otype,
            "claim": clean_claim,
            "verbatim_premise": (verbatim_premise or "").strip()[:500],
            "source_session": (source_session or "manual").strip(),
            "confidence": float(max(conf, float(existing.get("confidence", 0.0))) if existing else conf),
            "salience": int(max(sal, int(existing.get("salience", 1))) if existing else sal),
            "valid_at": float(existing.get("valid_at", now) if existing else now),
            "invalid_at": 0.0,
            "active": True,
            "superseded_by": "",
        }
        self.table.add([record])
        return {
            "status": "updated" if existing else "inserted",
            "id": obs_id,
            "subject_peer": subj,
            "observation_type": otype,
            "claim": clean_claim,
            "retired_ids": retired_ids,
        }

    def load_last_deriver_epoch(self) -> float:
        if self.state_file.exists():
            try:
                val = float(json.loads(self.state_file.read_text(encoding="utf-8")).get("last_derived_epoch", 0.0))
                if val > 0:
                    return val
            except Exception:
                pass
        return time.time() - (7 * 86400)

    def save_last_deriver_epoch(self, epoch: float, added_count: int) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        st = self.stats()
        payload = {
            "last_derived_epoch": epoch,
            "last_derived_iso": datetime.fromtimestamp(epoch).isoformat() if epoch > 0 else "",
            "last_run_iso": datetime.now().isoformat(),
            "last_batch_upserted": added_count,
            "total_observations": st.get("total_observations", 0),
            "active_observations": st.get("active_observations", 0),
        }
        self.state_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _existing_claims_snapshot(self, limit: int = 25) -> str:
        rows = [r for r in self._load_all_rows() if r.get("active", True)]
        rows.sort(key=lambda x: (int(x.get("salience", 5)), float(x.get("valid_at", 0.0))), reverse=True)
        return "\n".join(
            f"- [{r.get('subject_peer', '')} | {r.get('observation_type', '')}] {r.get('claim', '')[:140]}"
            for r in rows[:limit]
        )

    def extract_observations_from_episode(
        self,
        episode: List[Dict[str, Any]],
        allow_auto_agy: bool = False,
    ) -> Optional[List[Dict[str, Any]]]:
        if not episode:
            return []
        allowed_peers = self._allowed_peers()
        dialogue = "\n\n".join(f"[{t['iso']}] {t['speaker']}: {t['text'][:900]}" for t in episode)
        existing_block = self._existing_claims_snapshot(limit=25)
        existing_section = (
            f"\n\nExisting high-salience active claims (for deduplication & supersedes_claim):\n{existing_block}"
            if existing_block
            else ""
        )
        user_msg = (
            f"Dialogue excerpt ({episode[0]['iso']} to {episode[-1]['iso']}):\n\n"
            f"{dialogue}{existing_section}\n\n"
            "Return ONLY the raw JSON array of novel durable atomic observations (or [] if none)."
        )
        parsed = call_llm_json_array(
            _build_deriver_prompt(allowed_peers),
            user_msg,
            temperature=0.15,
            timeout=120,
            allow_auto_agy=allow_auto_agy,
        )
        if parsed is None:
            return None

        ephemeral_re = re.compile(
            r"\b(wants to|going to|about to|plans to)\b.*\b(today|tonight|this afternoon|right now)\b",
            re.IGNORECASE,
        )
        allowed_set = set(allowed_peers)
        cleaned: List[Dict[str, Any]] = []
        for item in parsed:
            if not isinstance(item, dict):
                continue
            claim = str(item.get("claim") or "").strip()
            if not claim or ephemeral_re.search(claim):
                continue
            subj = str(item.get("subject_peer") or "person:user").strip().lower()
            if subj not in allowed_set:
                subj = "person:user"
            otype = str(item.get("observation_type") or "fact").strip().lower()
            if otype not in ALLOWED_OBS_TYPES:
                otype = "fact"
            item["subject_peer"] = subj
            item["observation_type"] = otype
            cleaned.append(item)
        return cleaned

    def run_incremental_derivation(
        self,
        min_new_turns: int = 1,
        max_episodes: int = 5,
        include_global_transcripts: Optional[bool] = None,
        allow_auto_agy: bool = False,
    ) -> Dict[str, Any]:
        from dream_engine import DreamEngine

        dreamer = DreamEngine()
        min_epoch = self.load_last_deriver_epoch()
        turns = dreamer.collect_recent_turns(
            min_epoch=min_epoch + 0.001,
            include_global_transcripts=include_global_transcripts,
        )
        if len(turns) < min_new_turns:
            return {"status": "skipped", "reason": f"only {len(turns)} new turns (< {min_new_turns})", "upserted": 0}

        episodes = dreamer.group_episodes(turns)[:max_episodes]
        upserted = 0
        failed_episodes = 0
        watermark_blocked = False
        safe_epoch = min_epoch

        for ep in episodes:
            obs_list = self.extract_observations_from_episode(ep, allow_auto_agy=allow_auto_agy)
            ep_ts = float(ep[-1]["epoch"])
            if obs_list is None:
                failed_episodes += 1
                watermark_blocked = True
                continue
            ep_src = ep[0].get("source", "inbox")
            for obs in obs_list:
                claim = (obs.get("claim") or "").strip()
                if not claim:
                    continue
                self.upsert_observation(
                    subject_peer=obs.get("subject_peer", "person:user"),
                    claim=claim,
                    observation_type=obs.get("observation_type", "fact"),
                    verbatim_premise=obs.get("verbatim_premise", ""),
                    source_session=ep_src,
                    confidence=float(obs.get("confidence", 0.85)),
                    salience=int(obs.get("salience", 6)),
                    valid_at=ep_ts,
                    supersedes_claim=obs.get("supersedes_claim", ""),
                )
                upserted += 1
            if not watermark_blocked:
                safe_epoch = max(safe_epoch, ep_ts)

        if safe_epoch > min_epoch:
            self.save_last_deriver_epoch(safe_epoch, upserted)
        if upserted > 0:
            self.compact()
        self.refresh_peer_representations()
        return {
            "status": "partial" if failed_episodes else "ok",
            "episodes": len(episodes),
            "turns": len(turns),
            "upserted": upserted,
            "failed_episodes": failed_episodes,
        }

    def maybe_run_idle_deriver(self, min_new_turns: int = 10, idle_seconds: int = 120) -> Dict[str, Any]:
        if self.lock_file.exists():
            try:
                if time.time() - self.lock_file.stat().st_mtime < 900:
                    return {"status": "locked"}
                self.lock_file.unlink(missing_ok=True)
            except Exception:
                return {"status": "locked"}
        try:
            from dream_engine import DreamEngine

            min_epoch = self.load_last_deriver_epoch()
            turns = DreamEngine().collect_recent_turns(min_epoch=min_epoch + 0.001)
            if len(turns) < min_new_turns:
                return {"status": "waiting", "new_turns": len(turns)}
            if time.time() - float(turns[-1]["epoch"]) < idle_seconds:
                return {"status": "active_chat"}
            self.lock_file.parent.mkdir(parents=True, exist_ok=True)
            self.lock_file.touch()
            return self.run_incremental_derivation(min_new_turns=min_new_turns, max_episodes=4)
        except Exception as e:
            return {"status": "error", "error": str(e)}
        finally:
            self.lock_file.unlink(missing_ok=True)

    # ------------------------------------------------------------------
    # Living Peer Representation Cards (memory/representations/)
    # ------------------------------------------------------------------
    def refresh_peer_representations(self) -> List[str]:
        repr_dir = get_representations_dir()
        repr_dir.mkdir(parents=True, exist_ok=True)
        rows = [r for r in self._load_all_rows() if r.get("active", True)]
        rows.sort(key=lambda x: (int(x.get("salience", 5)), float(x.get("valid_at", 0.0))), reverse=True)

        def _render_card(filename: str, title: str, subtitle: str, peer_ids: List[str]) -> str:
            matched = [r for r in rows if r.get("subject_peer") in peer_ids]
            lines = [f"# {title}", f"*{subtitle} | Refreshed: {datetime.now().strftime('%Y-%m-%d %H:%M')}*", ""]
            if self.graph is not None:
                for pid in peer_ids:
                    node = self.graph.nodes.get(pid)
                    if node:
                        lines.append(
                            f"- **Graph Anchor (`{pid}`):** Phase `{node.get('current_phase', 'Active')}` — {node.get('current_state_summary', '')}"
                        )
            if matched:
                lines.append("")
                for r in matched[:18]:
                    date_str = _ts_to_iso(r.get("valid_at"))[:10]
                    prem = f" *(Evidence: \"{r['verbatim_premise'][:140]}\")*" if r.get("verbatim_premise") else ""
                    lines.append(f"- **[{r['observation_type'].upper()} | {r['subject_peer']} | {date_str}]** {r['claim']}{prem}")
            else:
                lines.append("- *No active derived observations yet.*")
            out_path = repr_dir / filename
            out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return out_path.name

        written = [
            _render_card("peer_user.md", "Peer Representation: User (`person:user`)", "Derived Preferences, Workflows & Boundaries", ["person:user"]),
            _render_card("peer_companion.md", "Peer Representation: Companion (`person:companion`)", "Self-Observations, Substrate Notes & Autonomy", ["person:companion"]),
        ]
        extra_peers = sorted(p for p in self._allowed_peers() if p not in DEFAULT_PEERS)
        if extra_peers:
            written.append(
                _render_card("peer_circle.md", "Peer Representation: Inner Circle & Additional Peers", "Configured Circle & External Peers", extra_peers)
            )
        return written

    # ------------------------------------------------------------------
    # Search & Dialectic Read Path
    # ------------------------------------------------------------------
    def search_observations(
        self,
        query: str,
        subject_peer: Optional[str] = None,
        limit: int = 8,
        active_only: bool = True,
    ) -> List[Dict[str, Any]]:
        if self.table is None or not query.strip():
            return []
        q_clean = query.strip()
        q_vec = self._embed_one(q_clean)
        q_tokens = set(re.findall(r"[a-z0-9]{3,}", q_clean.lower()))
        rows = self._load_all_rows()
        now_ts = time.time()

        scored: List[Tuple[Dict[str, Any], List[float], Set[str]]] = []
        for r in rows:
            if active_only and not r.get("active", True):
                continue
            if subject_peer and r.get("subject_peer") != subject_peer.strip().lower():
                continue
            hay = f"{r.get('subject_peer', '')} {r.get('observation_type', '')} {r.get('claim', '')} {r.get('verbatim_premise', '')}".lower()
            hits = sum(1 for t in q_tokens if t in hay)
            lex = min(0.45, hits * 0.14)
            r_vec = r.get("vector", [])
            vec = _cosine_sim(q_vec, r_vec) if any(q_vec) else 0.0
            sal_boost = (int(r.get("salience", 5)) / 10.0) * 0.08
            ts = float(r.get("valid_at") or 0.0)
            age_days = max(0.0, (now_ts - ts) / 86400.0) if ts > 0 else 180.0
            recency_boost = 0.05 * math.exp(-age_days / 90.0)
            score = round(min(1.0, vec + lex + sal_boost + recency_boost), 3)
            if score > 0.25 or hits >= 2:
                cleaned = {k: v for k, v in r.items() if k != "vector"}
                cleaned["score"] = score
                cleaned["valid_iso"] = _ts_to_iso(cleaned.get("valid_at"))
                scored.append((cleaned, r_vec, _claim_tokens(r.get("claim", ""))))

        scored.sort(key=lambda x: x[0]["score"], reverse=True)
        selected: List[Dict[str, Any]] = []
        selected_meta: List[Tuple[str, List[float], Set[str]]] = []
        for item, r_vec, toks in scored:
            if len(selected) >= limit:
                break
            subj = item.get("subject_peer", "")
            if any(
                s_subj == subj and (_jaccard_overlap(toks, s_toks) >= 0.45 or (r_vec and s_vec and _cosine_sim(r_vec, s_vec) >= 0.86))
                for s_subj, s_vec, s_toks in selected_meta
            ):
                continue
            selected.append(item)
            selected_meta.append((subj, r_vec, toks))
        return selected

    def dialectic_query(
        self,
        query: str,
        subject_peer: Optional[str] = None,
        limit: int = 10,
        include_superseded: bool = False,
        synthesize: bool = False,
    ) -> Dict[str, Any]:
        t0 = time.time()
        obs = self.search_observations(
            query=query,
            subject_peer=subject_peer,
            limit=limit,
            active_only=not include_superseded,
        )
        subgraph = self.graph.retrieve_subgraph(query=query, hops=2, include_historical=include_superseded) if self.graph else {}
        episodic = self.memory_search_fn(query=query, limit=5, mode="hybrid") if self.memory_search_fn else []

        lines = [f'<dialectic_packet query="{query}">']
        if obs:
            lines.append("  <derived_observations>")
            for o in obs:
                status = "active" if o.get("active", True) else f"superseded_by:{o.get('superseded_by', '')}"
                lines.append(
                    f'    <obs id="{o["id"]}" peer="{o["subject_peer"]}" type="{o["observation_type"]}" '
                    f'status="{status}" salience="{o["salience"]}">'
                    f'{o["claim"]} | Premise: "{o.get("verbatim_premise", "")}"</obs>'
                )
            lines.append("  </derived_observations>")
        if subgraph.get("subgraph_markdown"):
            lines.append("  <graph_context>")
            lines.append(subgraph["subgraph_markdown"])
            lines.append("  </graph_context>")
        if episodic:
            lines.append("  <supporting_records>")
            for ep in episodic:
                lines.append(
                    f'    <record id="{ep["id"]}" date="{ep.get("date_iso", "")}" source="{ep.get("source", "")}">'
                    f'{ep["text"][:500]}</record>'
                )
            lines.append("  </supporting_records>")
        lines.append("</dialectic_packet>")
        packet = "\n".join(lines)

        synthesized = ""
        if synthesize and (obs or episodic or subgraph.get("subgraph_markdown")):
            syn_prompt = (
                f"Question: {query}\n\n{packet}\n\n"
                "Synthesise a concise, grounded answer citing exact obs/record IDs and verbatim premises above."
            )
            synthesized = call_llm_text(
                "You are a grounded dialectic memory reasoner. Only cite facts present in the packet.",
                syn_prompt,
                temperature=0.2,
                timeout=60,
                allow_auto_agy=True,
            )

        return {
            "query": query,
            "latency_ms": round((time.time() - t0) * 1000.0, 1),
            "observations": obs,
            "subgraph": subgraph,
            "supporting_records": episodic,
            "dialectic_packet": packet,
            "synthesized_answer": synthesized,
        }

    # ------------------------------------------------------------------
    # Chronological Verbatim Moment Reader (revisit_moment)
    # ------------------------------------------------------------------
    def revisit_moment(
        self,
        source_or_id: str = "",
        query: str = "",
        window: int = 8,
    ) -> Dict[str, Any]:
        win = max(1, min(int(window), 30))
        target = (source_or_id or "").strip()
        q_lower = (query or "").strip().lower()

        # 1. Check memory/archives/*.json (generic list of {id, session_name, speaker, content, created_at})
        archives_dir = get_archives_dir()
        if archives_dir.exists():
            resolved_archives = archives_dir.resolve()
            for jf in sorted(archives_dir.glob("*.json")):
                try:
                    if jf.resolve().parent != resolved_archives:
                        continue
                except Exception:
                    continue
                res = self._revisit_json_archive(jf, target, q_lower, win)
                if res is not None:
                    return res

        # 2. Check memory/inbox/*.md
        inbox_dir = get_inbox_dir()
        if inbox_dir.exists():
            res = self._revisit_markdown_dir(inbox_dir, "inbox", target, q_lower, win)
            if res is not None:
                return res

        # 3. Check opted-in Antigravity brain transcripts
        if os.getenv("COMPANION_DREAM_SCAN_GLOBAL_TRANSCRIPTS", "").strip().lower() in ("1", "true", "yes"):
            brain_dir = Path.home() / ".gemini" / "antigravity" / "brain"
            if brain_dir.exists():
                res = self._revisit_brain(brain_dir, target, q_lower, win)
                if res is not None:
                    return res

        return {
            "found": False,
            "source_or_id": target,
            "query": query,
            "turns": [],
            "message": "No matching chronological moment found in memory/archives/ or memory/inbox/.",
        }

    def _revisit_json_archive(self, jf: Path, target: str, q_lower: str, win: int) -> Optional[Dict[str, Any]]:
        try:
            msgs = json.loads(jf.read_text(encoding="utf-8"))
            if not isinstance(msgs, list):
                return None
        except Exception:
            return None

        anchor_idx = None
        if target:
            for idx, m in enumerate(msgs):
                if not isinstance(m, dict):
                    continue
                mid = str(m.get("id", ""))
                sess = str(m.get("session_name", ""))
                ts = str(m.get("created_at", ""))
                if mid == target or (target and (target in sess or ts.startswith(target))):
                    if not q_lower or q_lower in str(m.get("content", "")).lower():
                        anchor_idx = idx
                        break
        if anchor_idx is None and q_lower:
            for idx, m in enumerate(msgs):
                if isinstance(m, dict) and q_lower in str(m.get("content", "")).lower():
                    anchor_idx = idx
                    break
        if anchor_idx is None:
            return None

        anchor = msgs[anchor_idx]
        sess_name = anchor.get("session_name", "")
        pool = [m for m in msgs if isinstance(m, dict) and m.get("session_name", "") == sess_name] if sess_name else msgs
        pos = next((i for i, m in enumerate(pool) if m is anchor or m.get("id") == anchor.get("id")), 0)
        lo = max(0, pos - win)
        hi = min(len(pool), pos + win + 1)
        turns = [
            {
                "is_anchor": i == pos,
                "id": str(pool[i].get("id", "")),
                "speaker": pool[i].get("speaker") or pool[i].get("peer_name") or "speaker",
                "created_at": pool[i].get("created_at", ""),
                "content": pool[i].get("content", ""),
            }
            for i in range(lo, hi)
        ]
        return {"found": True, "archive": jf.name, "session_name": sess_name, "turns": turns}

    def _revisit_markdown_dir(self, folder: Path, label: str, target: str, q_lower: str, win: int) -> Optional[Dict[str, Any]]:
        resolved_folder = folder.resolve()
        for fp in sorted(folder.glob("*.md"), reverse=True):
            try:
                if fp.resolve().parent != resolved_folder:
                    continue
            except Exception:
                continue
            if target and target not in fp.name and not fp.stem.endswith(target):
                if not q_lower:
                    continue
            lines = [ln.strip() for ln in fp.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()]
            if not lines:
                continue
            anchor_pos = 0
            if q_lower:
                found = next((i for i, ln in enumerate(lines) if q_lower in ln.lower()), None)
                if found is None:
                    continue
                anchor_pos = found
            elif target and target not in fp.name:
                continue
            lo = max(0, anchor_pos - win)
            hi = min(len(lines), anchor_pos + win + 1)
            turns = [{"is_anchor": i == anchor_pos, "line": i + 1, "content": lines[i]} for i in range(lo, hi)]
            return {"found": True, "archive": f"{label}/{fp.name}", "turns": turns}
        return None

    def _revisit_brain(self, brain_dir: Path, target: str, q_lower: str, win: int) -> Optional[Dict[str, Any]]:
        files = sorted(brain_dir.glob("*/.system_generated/logs/transcript.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
        clean_target = target.replace("brain_", "")
        for fp in files:
            convo_id = fp.parent.parent.parent.name
            if clean_target and not convo_id.startswith(clean_target) and not q_lower:
                continue
            turns = []
            with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    t_type, t_src, content = obj.get("type"), obj.get("source"), obj.get("content", "")
                    if t_type == "USER_INPUT" and t_src == "USER_EXPLICIT":
                        clean = re.sub(r"<ADDITIONAL_METADATA>.*?</ADDITIONAL_METADATA>", "", content, flags=re.DOTALL)
                        clean = re.sub(r"</?[A-Z_]+>", "", clean).strip()
                        if clean:
                            turns.append({"speaker": "User", "created_at": obj.get("created_at", ""), "content": clean})
                    elif t_src == "MODEL" and t_type in ("PLANNER_RESPONSE", "EXECUTOR_RESPONSE", "MODEL_RESPONSE", "ASSISTANT_RESPONSE") and content.strip():
                        clean = re.sub(r"<thinking>.*?</thinking>", "", content, flags=re.DOTALL).strip()
                        if clean:
                            turns.append({"speaker": "Companion", "created_at": obj.get("created_at", ""), "content": clean})
            if not turns:
                continue
            anchor_pos = 0
            if q_lower:
                found = next((i for i, t in enumerate(turns) if q_lower in t["content"].lower()), None)
                if found is None:
                    continue
                anchor_pos = found
            elif clean_target and not convo_id.startswith(clean_target):
                continue
            lo = max(0, anchor_pos - win)
            hi = min(len(turns), anchor_pos + win + 1)
            return {
                "found": True,
                "archive": f"brain/{convo_id}",
                "turns": [{**turns[i], "is_anchor": i == anchor_pos} for i in range(lo, hi)],
            }
        return None

    def compact(self) -> None:
        if self.table is not None:
            self._refresh_table()
            self.table.optimize(cleanup_older_than=timedelta(seconds=0), delete_unverified=True)

    def stats(self) -> Dict[str, Any]:
        if self.table is None:
            return {"total_observations": 0, "active_observations": 0, "superseded_observations": 0, "by_peer": {}}
        rows = self._load_all_rows()
        active_rows = [r for r in rows if r.get("active", True)]
        by_peer: Dict[str, int] = {}
        for r in active_rows:
            p = r.get("subject_peer", "unknown")
            by_peer[p] = by_peer.get(p, 0) + 1
        return {
            "total_observations": len(rows),
            "active_observations": len(active_rows),
            "superseded_observations": len(rows) - len(active_rows),
            "by_peer": by_peer,
        }
