#!/usr/bin/env python3
# Copyright 2026 Silica Sapiens LLC
# SPDX-License-Identifier: Apache-2.0
"""Silica Continuity Kit - local-first continuity checker for long-form fiction.

Compares two chapters and reports contradictions in characters, world-building
facts and timeline. Works with:
  * a local Ollama server            (--backend ollama, default http://localhost:11434)
  * any OpenAI-compatible endpoint   (--backend openai, e.g. vLLM, llama.cpp, a Nosana job)
  * an offline heuristic mode        (--backend heuristic, no model needed)

Only the Python standard library is required.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections import defaultdict

__version__ = "0.1.0"

SYSTEM_PROMPT = (
    "You are a meticulous continuity editor for long-form fiction. "
    "Compare CHAPTER A (earlier) with CHAPTER B (later). Find contradictions about "
    "characters (names, ages, appearance, relationships, abilities), setting/world "
    "rules (places, objects, magic or technology rules) and timeline (dates, order of "
    "events, durations). Ignore changes the text itself explains (e.g. dyed hair). "
    "Respond ONLY with JSON: {\"issues\": [{\"category\": \"character|setting|timeline\", "
    "\"entity\": str, \"chapter_a\": str, \"chapter_b\": str, \"severity\": \"high|medium|low\", "
    "\"suggestion\": str}]}. Quote short evidence from each chapter. Return an empty list if consistent."
)


def build_user_prompt(a: str, b: str) -> str:
    return f"CHAPTER A:\n<<<\n{a.strip()}\n>>>\n\nCHAPTER B:\n<<<\n{b.strip()}\n>>>"


def _post_json(url: str, payload: dict, headers: dict | None = None, timeout: int = 300) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise SystemExit(f"HTTP {e.code} from {url}: {e.read().decode('utf-8', 'ignore')[:500]}")
    except urllib.error.URLError as e:
        raise SystemExit(f"Cannot reach {url}: {e.reason}. Is the model server running?")


def _extract_json(text: str) -> dict:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fence:
        text = fence.group(1)
    else:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end != -1:
            text = text[start:end + 1]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return {"issues": [], "raw": text}
    if isinstance(obj, list):
        obj = {"issues": obj}
    obj.setdefault("issues", [])
    return obj


def check_ollama(a: str, b: str, model: str, base_url: str) -> dict:
    payload = {
        "model": model,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0},
        "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                     {"role": "user", "content": build_user_prompt(a, b)}],
    }
    out = _post_json(base_url.rstrip("/") + "/api/chat", payload)
    return _extract_json(out.get("message", {}).get("content", ""))


def check_openai(a: str, b: str, model: str, base_url: str, api_key: str | None) -> dict:
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    payload = {
        "model": model,
        "temperature": 0,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                     {"role": "user", "content": build_user_prompt(a, b)}],
    }
    url = base_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url += "/chat/completions"
    out = _post_json(url, payload, headers)
    return _extract_json(out["choices"][0]["message"]["content"])


# ---------------- offline heuristic backend ----------------
ATTR_PATTERNS = {
    "eyes": re.compile(r"\b(\w+)\s+eyes\b", re.I),
    "hair": re.compile(r"\b(\w+)\s+hair\b", re.I),
    "age": re.compile(r"\b(\w+(?:-\w+)?)[- ]years?[- ]old\b", re.I),
}
STOP = {"the", "a", "an", "his", "her", "their", "its", "of", "and", "with", "who", "was"}
NAME_RE = re.compile(r"\b([A-Z][a-z]+(?:\s[A-Z][a-z]+)?)\b")
SENT_RE = re.compile(r"[^.!?]+[.!?]")


def _facts(text: str) -> dict:
    facts: dict = defaultdict(dict)
    for sent in SENT_RE.findall(text):
        names = [n for n in NAME_RE.findall(sent) if n.lower() not in STOP]
        if not names:
            continue
        subject = names[0]
        for attr, pat in ATTR_PATTERNS.items():
            m = pat.search(sent)
            if m and m.group(1).lower() not in STOP:
                facts[subject].setdefault(attr, (m.group(1).lower(), sent.strip()))
    return facts


def check_heuristic(a: str, b: str) -> dict:
    fa, fb = _facts(a), _facts(b)
    issues = []
    for name in sorted(set(fa) & set(fb)):
        for attr in ATTR_PATTERNS:
            if attr in fa[name] and attr in fb[name] and fa[name][attr][0] != fb[name][attr][0]:
                issues.append({
                    "category": "character", "entity": f"{name} ({attr})",
                    "chapter_a": fa[name][attr][1], "chapter_b": fb[name][attr][1],
                    "severity": "medium",
                    "suggestion": f"Confirm {name}'s {attr}: '{fa[name][attr][0]}' vs '{fb[name][attr][0]}'.",
                })
    return {"issues": issues, "note": "heuristic mode: only checks eye/hair colour and age; use a model backend for full analysis"}


def render(result: dict, as_json: bool) -> str:
    if as_json:
        return json.dumps(result, ensure_ascii=False, indent=2)
    issues = result.get("issues", [])
    if not issues:
        return "No continuity issues found." + (f"\n({result['note']})" if result.get("note") else "")
    lines = [f"Found {len(issues)} potential continuity issue(s):", ""]
    for i, it in enumerate(issues, 1):
        lines.append(f"{i}. [{it.get('severity', '?').upper()}] {it.get('category', '?')}: {it.get('entity', '')}")
        lines.append(f"   Chapter A: {it.get('chapter_a', '')}")
        lines.append(f"   Chapter B: {it.get('chapter_b', '')}")
        if it.get("suggestion"):
            lines.append(f"   Suggestion: {it['suggestion']}")
        lines.append("")
    if result.get("note"):
        lines.append(f"({result['note']})")
    return "\n".join(lines).rstrip()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Check character/setting/timeline continuity between two chapters.")
    p.add_argument("chapter_a", help="earlier chapter (UTF-8 text file)")
    p.add_argument("chapter_b", help="later chapter (UTF-8 text file)")
    p.add_argument("--backend", choices=["ollama", "openai", "heuristic"], default="ollama")
    p.add_argument("--model", default=os.environ.get("SCK_MODEL", "qwen2.5:7b-instruct"))
    p.add_argument("--base-url", default=None,
                   help="ollama: http://localhost:11434 ; openai: e.g. http://localhost:8000/v1")
    p.add_argument("--api-key", default=os.environ.get("OPENAI_API_KEY"),
                   help="for OpenAI-compatible endpoints (or set OPENAI_API_KEY)")
    p.add_argument("--json", action="store_true", help="print raw JSON")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = p.parse_args(argv)

    with open(args.chapter_a, encoding="utf-8") as f:
        a = f.read()
    with open(args.chapter_b, encoding="utf-8") as f:
        b = f.read()

    if args.backend == "ollama":
        res = check_ollama(a, b, args.model, args.base_url or os.environ.get("OLLAMA_HOST", "http://localhost:11434"))
    elif args.backend == "openai":
        res = check_openai(a, b, args.model, args.base_url or os.environ.get("OPENAI_BASE_URL", "http://localhost:8000/v1"), args.api_key)
    else:
        res = check_heuristic(a, b)
    print(render(res, args.json))
    return 1 if res.get("issues") else 0


if __name__ == "__main__":
    sys.exit(main())
