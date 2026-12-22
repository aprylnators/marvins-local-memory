#!/usr/bin/env python3
"""
Warm HTTP Memory Daemon for Marvin's Local Memory Plugin (v3.0.0 — Sovereign Memory v3).
Keeps LanceDB + FastEmbed + BiTemporalGraphEngine + DeriverEngine hot in RAM on
localhost (configurable via COMPANION_MEMORY_PORT) for fast local recall across all harnesses.
"""

import asyncio
import json
import logging
import os
import sys
import threading
import time
from pathlib import Path

from aiohttp import web

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from memory_engine import LanceMemoryEngine
from paths import ensure_memory_layout, get_daemon_port, get_memory_root

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [MemoryDaemon] %(message)s")
logger = logging.getLogger("MemoryDaemon")

_engine = None
_engine_lock = threading.Lock()
_started_at = time.time()


def get_engine() -> LanceMemoryEngine:
    global _engine
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                ensure_memory_layout()
                logger.info(f"Pre-warming Sovereign Memory v3 at {get_memory_root()}...")
                engine = LanceMemoryEngine()
                st = engine.stats()
                logger.info(
                    f"Warm! Records: {st['total_records']} | Graph nodes: {st['graph'].get('active_nodes', 0)} | "
                    f"Observations: {st['derived_observations'].get('active_observations', 0)}"
                )
                _engine = engine
    return _engine


@web.middleware
async def security_middleware(request: web.Request, handler):
    port = get_daemon_port()
    host = (request.headers.get("Host") or "").lower()
    allowed_hosts = {"127.0.0.1", f"127.0.0.1:{port}", "localhost", f"localhost:{port}"}
    if host not in allowed_hosts:
        return web.json_response({"error": "Forbidden host"}, status=403)
    if "Origin" in request.headers or "Sec-Fetch-Site" in request.headers:
        return web.json_response({"error": "Cross-origin requests are not allowed"}, status=403)
    if request.method == "POST" and request.content_type != "application/json":
        return web.json_response({"error": "Content-Type must be application/json"}, status=415)
    return await handler(request)


async def _parse_json_object(request: web.Request) -> dict:
    if request.method != "POST":
        return {}
    raw = await request.read()
    if not raw or not raw.strip():
        return {}
    parsed = json.loads(raw.decode("utf-8"))
    if not isinstance(parsed, dict):
        raise ValueError("JSON body must be an object")
    return parsed


def _parse_bounded_int(val, default: int, min_val: int, max_val: int, field_name: str) -> int:
    if val is None or val == "":
        return default
    if isinstance(val, bool):
        raise ValueError(f"{field_name} must be an integer")
    return max(min_val, min(int(val), max_val))


async def health_handler(request: web.Request):
    try:
        eng = await asyncio.to_thread(get_engine)
        st = eng.stats()
        return web.json_response({
            "status": "healthy",
            "version": "3.0.0",
            "service": "Marvin's Local Memory Plugin Daemon (Sovereign Memory v3)",
            "port": get_daemon_port(),
            "configured": True,
            "total_records": st["total_records"],
            "graph": {k: v for k, v in st["graph"].items() if k != "graph_path"},
            "derived_observations": st["derived_observations"],
            "uptime_seconds": round(time.time() - _started_at, 1),
        })
    except Exception:
        logger.exception("health_handler failed")
        return web.json_response({"status": "error", "error": "Internal server error"}, status=500)


async def stats_handler(request: web.Request):
    try:
        eng = await asyncio.to_thread(get_engine)
        st = dict(eng.stats())
        st.pop("db_path", None)
        if isinstance(st.get("graph"), dict):
            st["graph"] = {k: v for k, v in st["graph"].items() if k != "graph_path"}
        return web.json_response(st)
    except Exception:
        logger.exception("stats_handler failed")
        return web.json_response({"error": "Internal server error"}, status=500)


async def deep_recall_handler(request: web.Request):
    try:
        try:
            data = await _parse_json_object(request)
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as e:
            return web.json_response({"error": f"Invalid JSON payload: {e}", "results": []}, status=400)

        raw_query = data.get("query") if "query" in data else request.query.get("query", "")
        if raw_query is not None and not isinstance(raw_query, str):
            return web.json_response({"error": "query must be a string", "results": []}, status=400)
        query = (raw_query or "").strip()

        try:
            limit = _parse_bounded_int(data["limit"] if "limit" in data else request.query.get("limit", 8), 8, 1, 50, "limit")
            hops = _parse_bounded_int(data["hops"] if "hops" in data else request.query.get("hops", 2), 2, 1, 3, "hops")
        except (ValueError, TypeError) as e:
            return web.json_response({"error": str(e), "results": []}, status=400)

        raw_hist = data.get("include_historical") if "include_historical" in data else request.query.get("include_historical", "false")
        include_hist = raw_hist if isinstance(raw_hist, bool) else str(raw_hist).strip().lower() == "true"

        eng = await asyncio.to_thread(get_engine)
        if not query:
            return web.json_response({
                "query": "",
                "latency_ms": 0.0,
                "state_dashboard": eng.graph.format_state_dashboard(),
                "subgraph": {"seed_nodes": [], "connected_nodes": [], "active_edges": [], "historical_edges": [], "subgraph_markdown": ""},
                "observations": [],
                "results": [],
            })

        return web.json_response(eng.deep_recall(query=query, limit=limit, hops=hops, include_historical=include_hist))
    except Exception:
        logger.exception("deep_recall error")
        return web.json_response({"error": "Internal server error", "results": []}, status=500)


async def search_handler(request: web.Request):
    try:
        try:
            data = await _parse_json_object(request)
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as e:
            return web.json_response({"error": f"Invalid JSON payload: {e}", "results": []}, status=400)

        raw_query = data.get("query") if "query" in data else request.query.get("query", "")
        if raw_query is not None and not isinstance(raw_query, str):
            return web.json_response({"error": "query must be a string", "results": []}, status=400)
        query = (raw_query or "").strip()
        if not query:
            return web.json_response({"query": "", "results": []})

        limit = _parse_bounded_int(data["limit"] if "limit" in data else request.query.get("limit", 8), 8, 1, 50, "limit")
        category = data["category"] if "category" in data else request.query.get("category")
        if category is not None and not isinstance(category, str):
            return web.json_response({"error": "category must be a string", "results": []}, status=400)
        mode = data["mode"] if "mode" in data else request.query.get("mode", "hybrid")
        if not isinstance(mode, str) or mode not in ("hybrid", "vector", "fts"):
            return web.json_response({"error": "mode must be one of: hybrid, vector, fts", "results": []}, status=400)

        eng = await asyncio.to_thread(get_engine)
        return web.json_response({"query": query, "results": eng.search(query=query, category=category, limit=limit, mode=mode)})
    except ValueError as e:
        return web.json_response({"error": str(e), "results": []}, status=400)
    except Exception:
        logger.exception("search error")
        return web.json_response({"error": "Internal server error", "results": []}, status=500)


async def graph_handler(request: web.Request):
    try:
        eng = await asyncio.to_thread(get_engine)
        if request.method == "POST":
            try:
                data = await _parse_json_object(request)
            except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as e:
                return web.json_response({"error": f"Invalid JSON payload: {e}"}, status=400)

            entity_id = data.get("entity_id")
            if not isinstance(entity_id, str) or not entity_id.strip():
                return web.json_response({"error": "entity_id must be a non-empty string"}, status=400)
            operation = data.get("operation", "UPDATE")
            if not isinstance(operation, str):
                return web.json_response({"error": "operation must be a string"}, status=400)

            res = eng.graph.apply_state_operation(
                operation=operation,
                entity_id=entity_id,
                name=data.get("name"),
                category=data.get("category"),
                current_phase=data.get("phase") or data.get("current_phase"),
                state_summary=data.get("summary") or data.get("state_summary"),
                next_step=data.get("next_step"),
                status=data.get("status"),
                relations=data.get("relations"),
            )
            return web.json_response(res)

        return web.json_response({
            "stats": eng.graph.stats(),
            "state_dashboard": eng.graph.format_state_dashboard(),
        })
    except ValueError as e:
        return web.json_response({"error": str(e)}, status=400)
    except Exception:
        logger.exception("graph error")
        return web.json_response({"error": "Internal server error"}, status=500)


async def dialectic_handler(request: web.Request):
    try:
        data = await _parse_json_object(request)
        query = (data.get("query") or request.query.get("query", "")).strip()
        if not query:
            return web.json_response({"error": "Query cannot be empty"}, status=400)
        subject_peer = data.get("subject_peer") or request.query.get("subject_peer") or None
        limit = _parse_bounded_int(data.get("limit", request.query.get("limit", 10)), 10, 1, 30, "limit")
        raw_sup = data.get("include_superseded", request.query.get("include_superseded", "false"))
        include_sup = raw_sup if isinstance(raw_sup, bool) else str(raw_sup).lower() == "true"
        raw_syn = data.get("synthesize", request.query.get("synthesize", "false"))
        synthesize = raw_syn if isinstance(raw_syn, bool) else str(raw_syn).lower() == "true"

        eng = await asyncio.to_thread(get_engine)
        res = await asyncio.to_thread(
            eng.deriver.dialectic_query,
            query=query,
            subject_peer=subject_peer,
            limit=limit,
            include_superseded=include_sup,
            synthesize=synthesize,
        )
        return web.json_response(res)
    except Exception:
        logger.exception("dialectic error")
        return web.json_response({"error": "Internal server error"}, status=500)


async def revisit_handler(request: web.Request):
    try:
        data = await _parse_json_object(request)
        source_or_id = (data.get("source_or_id") or request.query.get("source_or_id", "")).strip()
        query = (data.get("query") or request.query.get("query", "")).strip()
        window = _parse_bounded_int(data.get("window", request.query.get("window", 8)), 8, 1, 30, "window")
        eng = await asyncio.to_thread(get_engine)
        res = await asyncio.to_thread(eng.deriver.revisit_moment, source_or_id=source_or_id, query=query, window=window)
        return web.json_response(res)
    except Exception:
        logger.exception("revisit error")
        return web.json_response({"error": "Internal server error"}, status=500)


async def observations_handler(request: web.Request):
    try:
        eng = await asyncio.to_thread(get_engine)
        if request.method == "POST":
            data = await _parse_json_object(request)
            claim = str(data.get("claim") or "").strip()
            if not claim:
                return web.json_response({"error": "claim must be a non-empty string"}, status=400)
            res = eng.deriver.upsert_observation(
                subject_peer=str(data.get("subject_peer") or "person:user"),
                claim=claim,
                observation_type=str(data.get("observation_type") or "fact"),
                verbatim_premise=str(data.get("verbatim_premise") or ""),
                source_session=str(data.get("source_session") or "mid_chat"),
                confidence=float(data.get("confidence", 0.9)),
                salience=int(data.get("salience", 7)),
                supersedes_claim=str(data.get("supersedes_claim") or ""),
                supersedes_id=str(data.get("supersedes_id") or ""),
            )
            eng.deriver.refresh_peer_representations()
            return web.json_response(res)

        query = request.query.get("query", "").strip()
        subject_peer = request.query.get("subject_peer") or None
        limit = _parse_bounded_int(request.query.get("limit", 12), 12, 1, 100, "limit")
        include_sup = request.query.get("include_superseded", "false").lower() == "true"
        if query:
            obs = eng.deriver.search_observations(
                query=query,
                subject_peer=subject_peer,
                limit=limit,
                active_only=not include_sup,
            )
        else:
            all_rows = [
                {k: v for k, v in r.items() if k != "vector"}
                for r in eng.deriver._load_all_rows()
                if (include_sup or r.get("active", True))
                and (not subject_peer or r.get("subject_peer") == subject_peer.strip().lower())
            ]
            all_rows.sort(key=lambda x: (int(x.get("salience", 5)), float(x.get("valid_at", 0.0))), reverse=True)
            obs = all_rows[:limit]
        return web.json_response({"observations": obs, "stats": eng.deriver.stats()})
    except Exception:
        logger.exception("observations error")
        return web.json_response({"error": "Internal server error"}, status=500)


async def _deriver_idle_monitor(app: web.Application):
    await asyncio.sleep(90)
    while True:
        try:
            eng = await asyncio.to_thread(get_engine)
            res = await asyncio.to_thread(eng.deriver.maybe_run_idle_deriver, 10, 120)
            if res.get("status") in ("ok", "partial"):
                logger.info(f"Idle Deriver finished: {res}")
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.warning(f"Idle Deriver monitor warning: {e}")
        await asyncio.sleep(600)


async def _warm_on_startup(app: web.Application):
    app["warm_task"] = asyncio.create_task(asyncio.to_thread(get_engine))
    if os.getenv("COMPANION_ENABLE_IDLE_DERIVER", "0").strip().lower() in ("1", "true", "yes"):
        app["deriver_task"] = asyncio.create_task(_deriver_idle_monitor(app))


async def _shutdown_tasks(app: web.Application):
    for key in ("deriver_task", "warm_task"):
        t = app.get(key)
        if t:
            t.cancel()
            try:
                await t
            except asyncio.CancelledError:
                pass


def create_app() -> web.Application:
    app = web.Application(middlewares=[security_middleware], client_max_size=1024 * 1024)
    app.on_startup.append(_warm_on_startup)
    app.on_cleanup.append(_shutdown_tasks)
    app.router.add_get("/api/health", health_handler)
    app.router.add_get("/api/memory/stats", stats_handler)
    app.router.add_get("/api/memory/deep_recall", deep_recall_handler)
    app.router.add_post("/api/memory/deep_recall", deep_recall_handler)
    app.router.add_get("/api/memory/search", search_handler)
    app.router.add_post("/api/memory/search", search_handler)
    app.router.add_get("/api/memory/graph", graph_handler)
    app.router.add_post("/api/memory/graph", graph_handler)
    app.router.add_get("/api/memory/dialectic", dialectic_handler)
    app.router.add_post("/api/memory/dialectic", dialectic_handler)
    app.router.add_get("/api/memory/revisit", revisit_handler)
    app.router.add_post("/api/memory/revisit", revisit_handler)
    app.router.add_get("/api/memory/observations", observations_handler)
    app.router.add_post("/api/memory/observations", observations_handler)
    return app


if __name__ == "__main__":
    port = get_daemon_port()
    logger.info(f"Listening on http://127.0.0.1:{port}")
    web.run_app(create_app(), host="127.0.0.1", port=port, print=None)
