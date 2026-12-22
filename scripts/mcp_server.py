#!/usr/bin/env python3
"""
Zero-Dependency Universal Stdio MCP Server for Marvin's Local Memory Plugin (v3.0.0).
Exposes 8 tools across Antigravity, Claude Code, Cursor, Codex, Windsurf, OpenClaw, and any MCP client:
- deep_recall
- dialectic_query
- revisit_moment
- search_memory
- get_state
- set_state
- record_observation
- memory_health
Supports both newline-delimited JSON-RPC and Content-Length framed stdio messages.
"""

import json
import os
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from paths import get_daemon_port

MAX_RPC_CONTENT_LENGTH = 10 * 1024 * 1024

TOOLS = [
    {
        "name": "deep_recall",
        "description": "Unified multi-stage memory recall: Layer 2A live state dashboard, 1-2 hop Bi-Temporal Property Graph subgraph, Layer 3C derived observations, and top-K recency-weighted LanceDB episodic matches.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural language query or topic to recall."},
                "limit": {"type": "integer", "default": 8},
                "hops": {"type": "integer", "default": 2},
                "include_historical": {"type": "boolean", "default": False},
            },
            "required": ["query"],
        },
    },
    {
        "name": "dialectic_query",
        "description": "Premise-chain query across atomic derived observations, 2-hop graph, and verbatim supporting records (optional synthesis via configured localhost or API model).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Question or topic to reason over."},
                "subject_peer": {"type": "string", "default": "", "description": "Optional peer filter (e.g. person:user, person:companion)."},
                "limit": {"type": "integer", "default": 10},
                "include_superseded": {"type": "boolean", "default": False},
                "synthesize": {"type": "boolean", "default": False},
            },
            "required": ["query"],
        },
    },
    {
        "name": "revisit_moment",
        "description": "Pull verbatim +-window chronological turns around a historical moment from memory/archives/*.json, memory/inbox/*.md, or opted-in Antigravity transcripts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source_or_id": {"type": "string", "default": ""},
                "query": {"type": "string", "default": ""},
                "window": {"type": "integer", "default": 8},
            },
        },
    },
    {
        "name": "search_memory",
        "description": "Search indexed notes, logs, and consolidated memories using hybrid vector + BM25 search.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 8},
                "category": {"type": "string"},
                "mode": {"type": "string", "enum": ["hybrid", "vector", "fts"], "default": "hybrid"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_state",
        "description": "Return the current Live State Dashboard and Bi-Temporal Property Graph statistics.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "set_state",
        "description": "Record a deterministic mid-chat state transition (ADD, UPDATE, DELETE, NOOP) in the Bi-Temporal Property Graph, retiring superseded phases automatically.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "entity_id": {"type": "string"},
                "operation": {"type": "string", "enum": ["ADD", "UPDATE", "DELETE", "NOOP"], "default": "UPDATE"},
                "name": {"type": "string"},
                "category": {"type": "string"},
                "phase": {"type": "string"},
                "summary": {"type": "string"},
                "next_step": {"type": "string"},
            },
            "required": ["entity_id"],
        },
    },
    {
        "name": "record_observation",
        "description": "Record an atomic derived observation about a peer (with automatic semantic/explicit supersession) and refresh Living Peer Representation cards.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "subject_peer": {"type": "string", "default": "person:user"},
                "claim": {"type": "string"},
                "observation_type": {
                    "type": "string",
                    "default": "fact",
                    "enum": ["preference", "fact", "boundary", "emotional_pattern", "workflow", "project_shift", "self_growth", "inside_joke"],
                },
                "verbatim_premise": {"type": "string", "default": ""},
                "salience": {"type": "integer", "default": 7},
                "supersedes_claim": {"type": "string", "default": ""},
            },
            "required": ["subject_peer", "claim"],
        },
    },
    {
        "name": "memory_health",
        "description": "Check the warm memory daemon health, record count, graph node/edge counts, and derived observation counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _is_port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.25):
            return True
    except Exception:
        return False


def ensure_warm_daemon() -> int:
    port = get_daemon_port()
    if _is_port_open(port):
        return port
    daemon_script = str(SCRIPTS_DIR / "memory_daemon.py")
    py_exe = sys.executable
    kwargs: Dict[str, Any] = {"close_fds": True, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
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
    for _ in range(40):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1.0) as resp:
                if resp.status == 200:
                    return port
        except Exception:
            time.sleep(0.25)
    return port


def _http_json(url: str, method: str = "GET", payload: Optional[Dict[str, Any]] = None, timeout: float = 20.0) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def handle_tool_call(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    port = ensure_warm_daemon()
    base = f"http://127.0.0.1:{port}"

    if name == "deep_recall":
        params = urllib.parse.urlencode({
            "query": args.get("query", ""),
            "limit": max(1, min(int(args.get("limit", 8)), 50)),
            "hops": max(1, min(int(args.get("hops", 2)), 3)),
            "include_historical": str(bool(args.get("include_historical", False))).lower(),
        })
        return _http_json(f"{base}/api/memory/deep_recall?{params}")

    if name == "dialectic_query":
        payload = {
            "query": args.get("query", ""),
            "subject_peer": args.get("subject_peer", "") or None,
            "limit": max(1, min(int(args.get("limit", 10)), 30)),
            "include_superseded": bool(args.get("include_superseded", False)),
            "synthesize": bool(args.get("synthesize", False)),
        }
        return _http_json(f"{base}/api/memory/dialectic", method="POST", payload=payload, timeout=60.0)

    if name == "revisit_moment":
        payload = {
            "source_or_id": args.get("source_or_id", ""),
            "query": args.get("query", ""),
            "window": max(1, min(int(args.get("window", 8)), 30)),
        }
        return _http_json(f"{base}/api/memory/revisit", method="POST", payload=payload)

    if name == "search_memory":
        payload: Dict[str, Any] = {
            "query": args.get("query", ""),
            "limit": max(1, min(int(args.get("limit", 8)), 50)),
            "mode": args.get("mode", "hybrid"),
        }
        if args.get("category"):
            payload["category"] = args["category"]
        return _http_json(f"{base}/api/memory/search", method="POST", payload=payload)

    if name == "get_state":
        return _http_json(f"{base}/api/memory/graph")

    if name == "set_state":
        return _http_json(f"{base}/api/memory/graph", method="POST", payload=args)

    if name == "record_observation":
        return _http_json(f"{base}/api/memory/observations", method="POST", payload=args)

    if name == "memory_health":
        return _http_json(f"{base}/api/health")

    raise ValueError(f"Unknown tool: {name}")


def read_rpc_message() -> Tuple[Optional[Dict[str, Any]], str]:
    stream = sys.stdin.buffer
    while True:
        line_bytes = stream.readline()
        if not line_bytes:
            return None, "jsonl"
        line = line_bytes.decode("utf-8", errors="replace").strip()
        if not line:
            continue
        if line.lower().startswith("content-length:"):
            length = int(line.split(":", 1)[1].strip())
            if not (0 <= length <= MAX_RPC_CONTENT_LENGTH):
                raise ValueError(f"Content-Length out of bounds: {length}")
            while True:
                hdr = stream.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
            return json.loads(stream.read(length).decode("utf-8", errors="replace")), "lsp"
        return json.loads(line), "jsonl"


def write_rpc_message(obj: Dict[str, Any], framing: str):
    raw = json.dumps(obj, ensure_ascii=False)
    out = sys.stdout.buffer
    if framing == "lsp":
        encoded = raw.encode("utf-8")
        out.write(f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii"))
        out.write(encoded)
    else:
        out.write((raw + "\n").encode("utf-8"))
    out.flush()


def main():
    while True:
        try:
            msg, framing = read_rpc_message()
        except (json.JSONDecodeError, ValueError) as e:
            write_rpc_message({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {e}"}}, "jsonl")
            continue
        if msg is None:
            break
        if not isinstance(msg, dict):
            write_rpc_message({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}, framing)
            continue
        req_id = msg.get("id")
        method = msg.get("method", "")
        params = msg.get("params") or {}
        if method == "notifications/initialized" or req_id is None:
            continue
        try:
            if method == "initialize":
                result = {
                    "protocolVersion": params.get("protocolVersion", "2024-11-05"),
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "marvins-local-memory", "version": "3.0.0"},
                }
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                data = handle_tool_call(params.get("name", ""), params.get("arguments") or {})
                result = {"content": [{"type": "text", "text": json.dumps(data, indent=2, ensure_ascii=False)}], "isError": False}
            else:
                write_rpc_message({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}, framing)
                continue
            write_rpc_message({"jsonrpc": "2.0", "id": req_id, "result": result}, framing)
        except Exception as e:
            if method == "tools/call":
                write_rpc_message({"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": f"Error: {e}"}], "isError": True}}, framing)
            else:
                write_rpc_message({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32000, "message": str(e)}}, framing)


if __name__ == "__main__":
    main()
