#!/usr/bin/env python3
"""Condensed timeline of the current Claude Code session, read from its JSONL transcript.

Why: after auto-compaction, the opening messages of a long session are only
available as a lossy summary in context. The raw transcript on disk still holds
them verbatim. This script prints, in order:
  - every user message (verbatim, truncated if huge)
  - assistant text replies (truncated)
  - tool calls, one line each (tool name + the most telling argument)
  - compaction summaries, flagged as such

Usage:
  session_timeline.py                 # current session (CLAUDE_CODE_SESSION_ID or newest transcript for cwd)
  session_timeline.py --file X.jsonl  # explicit transcript
  session_timeline.py --list          # list transcripts for this project
Options: --max-user N (default 4000 chars), --max-assistant N (default 600), --no-tools
"""
import argparse, glob, json, os, sys

PROJECTS = os.path.expanduser("~/.claude/projects")


def project_dir(cwd):
    slug = "".join(c if c.isalnum() else "-" for c in cwd)
    return os.path.join(PROJECTS, slug)


def find_transcript(args):
    if args.file:
        return args.file
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID") or os.environ.get("CLAUDE_SESSION_ID")
    if sid:
        hits = glob.glob(os.path.join(PROJECTS, "*", f"{sid}.jsonl"))
        if hits:
            return hits[0]
    # Fallback: newest transcript of this project, then newest overall.
    for pattern in (os.path.join(project_dir(os.getcwd()), "*.jsonl"), os.path.join(PROJECTS, "*", "*.jsonl")):
        files = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
        if files:
            return files[0]
    return None


def cut(text, n):
    text = text.strip()
    return text if len(text) <= n else text[:n] + f" […+{len(text) - n} car.]"


TOOL_KEYS = ("file_path", "path", "command", "pattern", "description", "skill", "query", "url", "prompt")


def tool_line(block):
    name = block.get("name", "?")
    inp = block.get("input") or {}
    detail = ""
    if name == "Bash":
        detail = inp.get("description") or inp.get("command", "")
    else:
        for k in TOOL_KEYS:
            if inp.get(k):
                detail = str(inp[k])
                break
    return f"{name}: {cut(' '.join(str(detail).split()), 160)}" if detail else name


def is_noise(text):
    t = text.lstrip()
    return t.startswith(("<local-command-", "<command-name>", "<system-reminder>", "Caveat:")) or not t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--max-user", type=int, default=4000)
    ap.add_argument("--max-assistant", type=int, default=600)
    ap.add_argument("--no-tools", action="store_true")
    args = ap.parse_args()

    if args.list:
        for f in sorted(glob.glob(os.path.join(project_dir(os.getcwd()), "*.jsonl")), key=os.path.getmtime):
            print(f, os.path.getsize(f))
        return

    path = find_transcript(args)
    if not path or not os.path.exists(path):
        sys.exit("Aucun transcript trouvé : se fier au contexte de la conversation.")

    print(f"# Transcript : {path}\n")
    pending_tools = []

    def flush_tools():
        if pending_tools and not args.no_tools:
            print("  [outils] " + " | ".join(pending_tools))
        pending_tools.clear()

    for raw in open(path, encoding="utf-8", errors="replace"):
        try:
            d = json.loads(raw)
        except json.JSONDecodeError:
            continue
        kind = d.get("type")
        if kind not in ("user", "assistant") or d.get("isSidechain"):
            continue
        ts = (d.get("timestamp") or "")[:16].replace("T", " ")
        content = (d.get("message") or {}).get("content")
        blocks = [{"type": "text", "text": content}] if isinstance(content, str) else (content or [])

        if kind == "user":
            texts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
            texts = [t for t in texts if not is_noise(t)]
            if not texts or d.get("isMeta"):
                continue
            flush_tools()
            label = "RÉSUMÉ DE COMPACTION" if d.get("isCompactSummary") else "UTILISATEUR"
            print(f"\n## [{ts}] {label}\n{cut(chr(10).join(texts), args.max_user)}")
        else:
            for b in blocks:
                if b.get("type") == "text" and b.get("text", "").strip():
                    flush_tools()
                    print(f"\n[{ts}] CLAUDE : {cut(b['text'], args.max_assistant)}")
                elif b.get("type") == "tool_use":
                    pending_tools.append(tool_line(b))
    flush_tools()


if __name__ == "__main__":
    main()
