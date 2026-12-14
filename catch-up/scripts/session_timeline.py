#!/usr/bin/env python3
"""Condensed timeline of the current Claude Code session, read from its JSONL transcript.

Why: after auto-compaction, the opening messages of a long session are only
available as a lossy summary in context. The raw transcript on disk still holds
them verbatim. This script prints, in order:
  - every user message (verbatim, truncated if huge)
  - assistant text replies (truncated)
  - tool calls, one line each (tool name + the most telling argument)
  - compaction summaries, flagged as such
and ends with an inventory of deliverables: links worth opening (artifacts,
docs, PRs, deploys, local servers…) and files written or sent to the user.

Usage:
  session_timeline.py                 # current session (CLAUDE_CODE_SESSION_ID or newest transcript for cwd)
  session_timeline.py --file X.jsonl  # explicit transcript
  session_timeline.py --list          # list transcripts for this project
  session_timeline.py --links-only     # only the deliverables inventory
Options: --max-user N (default 4000 chars), --max-assistant N (default 600), --no-tools
"""
import argparse, glob, json, os, re, sys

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


URL_RE = re.compile(r"https?://[^\s<>()\[\]{}\"'`|\\]+")
# Hosts that are almost always noise (docs, registries, API endpoints, CDNs).
NOISE_HOSTS = re.compile(
    r"^(api\.github\.com|raw\.githubusercontent\.com|objects\.githubusercontent\.com|codeload\.github\.com|"
    r"registry\.(npmjs|yarnpkg)\.org|pypi\.org|files\.pythonhosted\.org|docs?\.|developer\.|schemas?\.|"
    r"www\.w3\.org|json-schema\.org|fonts\.|cdn\.|unpkg\.com|cdnjs\.|nodejs\.org|code\.claude\.com|"
    r"(www\.)?npmjs\.com|crates\.io|rubygems\.org|proxy\.golang\.org)", re.I)
# Tools whose result is a deliverable (publish, deploy, share, create...).
PRODUCER_TOOL = re.compile(r"publish|deploy|share|create|upload|artifact|docs|send_?user_?file|preview|start", re.I)
PRODUCER_CMD = re.compile(r"deploy|publish|gh |pulls|serve|dev\b|start|preview|vercel|netlify|wrangler|firebase|fly |ngrok|tunnel", re.I)
FILE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")


def categorize(url):
    host = re.sub(r"^https?://", "", url).split("/")[0].lower()
    if re.match(r"^(localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])(:|$)", host):
        return "Serveur local (accessible seulement depuis la machine qui l'exécute)"
    if host.endswith("claude.ai") or host.endswith("claude.com"):
        if "/code/" in url:
            return "Session Claude Code"
        return "Artefact / document Claude"
    if host == "github.com":
        if "/pull/" in url:
            return "Pull request"
        return "GitHub (dépôt, branche, commit)"
    return "Autre lien (déploiement, preview, service…)"


def urls_in(text):
    out = []
    for u in URL_RE.findall(text or ""):
        u = u.rstrip(".,;:!?*_'\"")
        host = re.sub(r"^https?://", "", u).split("/")[0]
        if not NOISE_HOSTS.match(host):
            out.append(u)
    return out


def result_text(block):
    c = block.get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "\n".join(x.get("text", "") for x in c if isinstance(x, dict))
    return ""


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
    ap.add_argument("--links-only", action="store_true")
    args = ap.parse_args()

    if args.list:
        for f in sorted(glob.glob(os.path.join(project_dir(os.getcwd()), "*.jsonl")), key=os.path.getmtime):
            print(f, os.path.getsize(f))
        return

    path = find_transcript(args)
    if not path or not os.path.exists(path):
        sys.exit("Aucun transcript trouvé : se fier au contexte de la conversation.")

    if not args.links_only:
        print(f"# Transcript : {path}\n")
    pending_tools = []
    tool_by_id = {}          # tool_use_id -> (name, input)
    links = {}               # url -> [category, first_ts, last_ts, source]
    files = {}               # path -> set of actions
    out = (lambda *a, **k: None) if args.links_only else print

    def add_link(url, ts, source):
        if url in links:
            links[url][2] = ts
        else:
            links[url] = [categorize(url), ts, ts, source]

    def flush_tools():
        if pending_tools and not args.no_tools:
            out("  [outils] " + " | ".join(pending_tools))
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
            for b in blocks:
                if b.get("type") != "tool_result":
                    continue
                name, inp = tool_by_id.get(b.get("tool_use_id"), ("?", {}))
                cmd = str(inp.get("command", "")) if name == "Bash" else ""
                producer = PRODUCER_TOOL.search(name) or (cmd and PRODUCER_CMD.search(cmd))
                for u in urls_in(result_text(b)):
                    cat = categorize(u)
                    if producer or not cat.startswith("Autre"):
                        add_link(u, ts, f"résultat de {name}" + (f" ({cut(cmd, 60)})" if cmd else ""))
            texts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
            texts = [t for t in texts if not is_noise(t)]
            if not texts or d.get("isMeta"):
                continue
            flush_tools()
            label = "RÉSUMÉ DE COMPACTION" if d.get("isCompactSummary") else "UTILISATEUR"
            out(f"\n## [{ts}] {label}\n{cut(chr(10).join(texts), args.max_user)}")
        else:
            for b in blocks:
                if b.get("type") == "text" and b.get("text", "").strip():
                    flush_tools()
                    out(f"\n[{ts}] CLAUDE : {cut(b['text'], args.max_assistant)}")
                    for u in urls_in(b["text"]):
                        add_link(u, ts, "cité par Claude")
                elif b.get("type") == "tool_use":
                    pending_tools.append(tool_line(b))
                    name, inp = b.get("name", "?"), b.get("input") or {}
                    tool_by_id[b.get("id")] = (name, inp)
                    if name in FILE_TOOLS and inp.get("file_path"):
                        files.setdefault(inp["file_path"], set()).add("créé/écrasé" if name == "Write" else "modifié")
                    if name == "SendUserFile":
                        for f in inp.get("files") or []:
                            files.setdefault(f, set()).add("envoyé à l'utilisateur")
    flush_tools()

    print("\n\n# Livrables repérés (à vérifier : un lien peut être périmé)")
    if links:
        by_cat = {}
        for url, (cat, first, last, src) in links.items():
            by_cat.setdefault(cat, []).append((last, url, src))
        for cat, items in by_cat.items():
            print(f"\n## {cat}")
            for last, url, src in sorted(items):
                print(f"- {url}  [dernière mention {last}, {src}]")
    else:
        print("\nAucun lien repéré dans le transcript.")
    if files:
        print("\n## Fichiers écrits ou envoyés pendant la session")
        for f, acts in files.items():
            state = "" if os.path.exists(f) else "  (n'existe plus)"
            print(f"- {f}  [{', '.join(sorted(acts))}]{state}")


if __name__ == "__main__":
    main()
