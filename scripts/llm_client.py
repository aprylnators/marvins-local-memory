# -*- coding: utf-8 -*-
"""
Zero-Dependency Universal OpenAI-Compatible & Localhost LLM Client
for Marvin's Local Memory Plugin.

Works with:
- Any localhost OpenAI-compatible server (Ollama, LM Studio, llama.cpp, vLLM, Jan) — 100% offline, zero API keys.
- Any preferred OpenAI-compatible API provider (OpenRouter, Gemini OpenAI endpoint, Groq, Mistral, etc.)
  via COMPANION_LLM_BASE_URL, COMPANION_LLM_MODEL, and optional COMPANION_LLM_API_KEY.
- Optional fallback chain (COMPANION_LLM_FALLBACK_MODELS, COMPANION_LLM_FALLBACK_BASE_URL, COMPANION_LLM_FALLBACK_MODEL).
- Optional COMPANION_LLM_FREE_ONLY=1 guardrail (rejects models without ':free' suffix on non-localhost endpoints).
- Optional local CLI pipe fallback (COMPANION_DREAM_CMD) via stdin with silent Windows execution.
"""

import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_LOCAL_BASE_URL = ""
DEFAULT_LOCAL_MODEL = ""


class _NoAuthRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Block redirects when Authorization headers are sent or scheme downgrades occur."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old_parsed = urllib.parse.urlparse(req.full_url)
        new_parsed = urllib.parse.urlparse(newurl)
        has_auth = req.has_header("Authorization") or req.has_header("authorization")
        if has_auth:
            raise urllib.error.HTTPError(
                req.full_url,
                code,
                "Refusing redirect with Authorization header",
                headers,
                fp,
            )
        if old_parsed.scheme == "https" and new_parsed.scheme != "https":
            raise urllib.error.HTTPError(
                req.full_url,
                code,
                "Refusing HTTPS-to-HTTP redirect downgrade",
                headers,
                fp,
            )
        if (old_parsed.hostname or "").lower() != (new_parsed.hostname or "").lower():
            raise urllib.error.HTTPError(
                req.full_url,
                code,
                "Refusing cross-host redirect",
                headers,
                fp,
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_SAFE_OPENER = urllib.request.build_opener(_NoAuthRedirectHandler())


def _is_localhost_url(url: str) -> bool:
    try:
        host = (urllib.parse.urlparse(url).hostname or "").lower()
        return host in ("127.0.0.1", "localhost", "::1")
    except Exception:
        return False


def _normalize_completions_url(base_url: str) -> str:
    clean = base_url.strip().rstrip("/")
    if clean.endswith("/chat/completions"):
        return clean
    return f"{clean}/chat/completions"


def _strip_reasoning_and_fences(raw: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<reasoning>.*?</reasoning>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = text.strip()
    text = re.sub(r"^```[a-zA-Z0-9_-]*\s*\n?", "", text)
    text = re.sub(r"\n?```\s*$", "", text)
    return text.strip()


def _extract_balanced_json_objects(text: str) -> List[str]:
    objs: List[str] = []
    depth = 0
    in_string = False
    escape = False
    start = -1
    for idx, ch in enumerate(text):
        if escape:
            escape = False
            continue
        if ch == "\\" and in_string:
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "{":
            if depth == 0:
                start = idx
            depth += 1
        elif ch == "}":
            if depth > 0:
                depth -= 1
                if depth == 0 and start >= 0:
                    objs.append(text[start : idx + 1])
                    start = -1
    return objs


def parse_llm_json_array(raw: str) -> Optional[List[Dict[str, Any]]]:
    """Parse a JSON array of objects from LLM output with reasoning-tag stripping and per-object recovery."""
    if not raw or not raw.strip():
        return None
    cleaned = _strip_reasoning_and_fences(raw)
    if not cleaned:
        return None
    if cleaned == "[]" or (re.search(r"\[\s*\]", cleaned) and "{" not in cleaned):
        return []

    def _clean_commas(s: str) -> str:
        return re.sub(r",\s*([}\]])", r"\1", s)

    first_bracket = cleaned.find("[")
    last_bracket = cleaned.rfind("]")
    candidate = (
        cleaned[first_bracket : last_bracket + 1]
        if (first_bracket >= 0 and last_bracket > first_bracket)
        else cleaned
    )
    for attempt in (candidate, _clean_commas(candidate)):
        try:
            parsed = json.loads(attempt)
            if isinstance(parsed, list):
                return [x for x in parsed if isinstance(x, dict)]
        except Exception:
            pass

    recovered: List[Dict[str, Any]] = []
    for obj_str in _extract_balanced_json_objects(cleaned):
        for attempt in (obj_str, _clean_commas(obj_str)):
            try:
                obj = json.loads(attempt)
                if isinstance(obj, dict):
                    recovered.append(obj)
                    break
            except Exception:
                continue
    return recovered if recovered else None


def _build_http_candidates() -> List[Dict[str, str]]:
    """Build ordered list of (base_url, model, api_key) endpoints from environment variables."""
    base_url = os.getenv("COMPANION_LLM_BASE_URL", DEFAULT_LOCAL_BASE_URL).strip()
    primary_model = os.getenv("COMPANION_LLM_MODEL", DEFAULT_LOCAL_MODEL).strip()
    api_key = os.getenv("COMPANION_LLM_API_KEY", "").strip()
    free_only = os.getenv("COMPANION_LLM_FREE_ONLY", "").strip().lower() in ("1", "true", "yes")

    candidates: List[Dict[str, str]] = []

    def _add(url: str, model: str, key: str) -> None:
        if not url or not model:
            return
        if free_only and not _is_localhost_url(url) and not model.endswith(":free"):
            return
        candidates.append({"url": url, "model": model, "api_key": key})

    _add(base_url, primary_model, api_key)

    extra_models = os.getenv("COMPANION_LLM_FALLBACK_MODELS", "").strip()
    if extra_models:
        for m in extra_models.split(","):
            m_clean = m.strip()
            if m_clean and m_clean != primary_model:
                _add(base_url, m_clean, api_key)

    fb_url = os.getenv("COMPANION_LLM_FALLBACK_BASE_URL", "").strip()
    fb_model = os.getenv("COMPANION_LLM_FALLBACK_MODEL", "").strip()
    fb_key = os.getenv("COMPANION_LLM_FALLBACK_API_KEY", "").strip()
    if fb_url and fb_model:
        _add(fb_url, fb_model, fb_key)

    return candidates


def _validate_endpoint_url(url: str) -> Optional[str]:
    """Allow https:// for remote hosts; allow http:// strictly for loopback hosts."""
    try:
        parsed = urllib.parse.urlparse(url.strip())
        scheme = (parsed.scheme or "").lower()
        host = (parsed.hostname or "").lower()
        if not host:
            return None
        if scheme == "https":
            return host
        if scheme == "http" and host in ("127.0.0.1", "localhost", "::1"):
            return host
        return None
    except Exception:
        return None


def _resolve_cli_cmd(cli_cmd: Optional[str] = None, allow_auto_agy: bool = False) -> List[str]:
    is_posix = os.name != "nt"
    if cli_cmd:
        return shlex.split(cli_cmd, posix=is_posix)
    env_cmd = os.getenv("COMPANION_DREAM_CMD", "").strip()
    if env_cmd:
        return shlex.split(env_cmd, posix=is_posix)
    if not allow_auto_agy:
        return []
    agy_bin = shutil.which("agy")
    if not agy_bin and os.name == "nt":
        cand = Path(os.environ.get("LOCALAPPDATA", "")) / "agy" / "bin" / "agy.exe"
        if cand.exists():
            agy_bin = str(cand)
    return [agy_bin, "--disable-slash-commands", "-p"] if agy_bin else []


def _call_openai_endpoint(
    base_url: str,
    model: str,
    api_key: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
    timeout: int = 120,
    max_tokens: int = 4096,
) -> Optional[str]:
    url = _normalize_completions_url(base_url)
    host = _validate_endpoint_url(url)
    if not host:
        print("[LLMClient] Refusing unencrypted http:// request to remote host; use https:// or localhost.")
        return None
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload: Dict[str, Any] = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with _SAFE_OPENER.open(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            choices = data.get("choices") or []
            if choices:
                content = (choices[0].get("message") or {}).get("content")
                if isinstance(content, str) and content.strip():
                    return content.strip()
    except urllib.error.HTTPError as e:
        print(f"[LLMClient] Endpoint ({model} @ {host}) skipped: HTTP {e.code}")
    except Exception as e:
        print(f"[LLMClient] Endpoint ({model} @ {host}) skipped: {type(e).__name__}")
    return None


def _call_cli_fallback(
    full_prompt: str,
    cli_cmd: Optional[str] = None,
    timeout: int = 120,
    allow_auto_agy: bool = False,
) -> Optional[str]:
    cmd = _resolve_cli_cmd(cli_cmd, allow_auto_agy=allow_auto_agy)
    if not cmd:
        return None
    try:
        run_kwargs: Dict[str, Any] = {"cwd": tempfile.gettempdir()}
        if os.name == "nt":
            run_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0  # SW_HIDE
            run_kwargs["startupinfo"] = si
        res = subprocess.run(
            cmd,
            input=full_prompt,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout,
            **run_kwargs,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
        if res.returncode != 0:
            print(f"[LLMClient] CLI exited {res.returncode}")
    except Exception as e:
        print(f"[LLMClient] CLI fallback skipped: {type(e).__name__}")
    return None


def call_llm_text(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
    timeout: int = 120,
    max_tokens: int = 4096,
    cli_cmd: Optional[str] = None,
    allow_auto_agy: bool = False,
) -> str:
    """Try configured HTTP endpoints in order, then local CLI pipe if explicitly enabled."""
    for c in _build_http_candidates():
        out = _call_openai_endpoint(
            c["url"],
            c["model"],
            c["api_key"],
            system_prompt,
            user_prompt,
            temperature=temperature,
            timeout=timeout,
            max_tokens=max_tokens,
        )
        if out:
            return out
    cli_out = _call_cli_fallback(
        f"{system_prompt}\n\n{user_prompt}",
        cli_cmd=cli_cmd,
        timeout=timeout,
        allow_auto_agy=allow_auto_agy,
    )
    return cli_out or ""


def call_llm_json_array(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.15,
    timeout: int = 120,
    max_tokens: int = 8192,
    cli_cmd: Optional[str] = None,
    allow_auto_agy: bool = False,
) -> Optional[List[Dict[str, Any]]]:
    """
    Try each configured OpenAI-compatible / localhost endpoint and parse JSON.
    If an endpoint returns malformed JSON, automatically falls back to the next
    configured model/endpoint and finally to COMPANION_DREAM_CMD CLI if enabled.
    Returns None only when all providers fail (distinct from valid empty []).
    """
    for c in _build_http_candidates():
        out = _call_openai_endpoint(
            c["url"],
            c["model"],
            c["api_key"],
            system_prompt,
            user_prompt,
            temperature=temperature,
            timeout=timeout,
            max_tokens=max_tokens,
        )
        if not out:
            continue
        parsed = parse_llm_json_array(out)
        if parsed is not None:
            return parsed
        print(f"[LLMClient] Malformed JSON from {c['model']}, trying next fallback...")

    cli_out = _call_cli_fallback(
        f"{system_prompt}\n\n{user_prompt}",
        cli_cmd=cli_cmd,
        timeout=timeout,
        allow_auto_agy=allow_auto_agy,
    )
    if cli_out:
        return parse_llm_json_array(cli_out)
    return None
