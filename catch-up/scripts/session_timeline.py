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
import argparse, glob, json, os, re, signal, sys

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
# Hosts that are almost always noise (docs, registries, API endpoints, CDNs, placeholders).
NOISE_HOSTS = re.compile(
    r"^(api\.github\.com|uploads\.github\.com|raw\.githubusercontent\.com|objects\.githubusercontent\.com|"
    r"codeload\.github\.com|avatars\.githubusercontent\.com|registry\.(npmjs|yarnpkg)\.org|pypi\.org|"
    r"files\.pythonhosted\.org|docs?\.|developers?\.|schemas?\.|support\.|help\.|www\.w3\.org|json-schema\.org|"
    r"fonts\.|cdn\.|unpkg\.com|cdnjs\.|nodejs\.org|code\.claude\.com|(www\.)?npmjs\.com|crates\.io|"
    r"rubygems\.org|proxy\.golang\.org|(www\.)?example\.(com|org|net))(:|$)", re.I)
DEPLOY_HOSTS = re.compile(
    r"\.(vercel\.app|netlify\.app|pages\.dev|workers\.dev|fly\.dev|herokuapp\.com|onrender\.com|run\.app|"
    r"github\.io|web\.app|firebaseapp\.com|amplifyapp\.com|azurestaticapps\.net|railway\.app|surge\.sh|"
    r"ngrok(-free)?\.(app|io|dev)|trycloudflare\.com|loca\.lt|csb\.app|stackblitz\.io)$", re.I)
LOCAL_HOST = re.compile(r"^(localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]):\d+$", re.I)
# github.com/<first segment> that are product pages, not repositories.
GITHUB_RESERVED = {"apps", "settings", "login", "logout", "orgs", "marketplace", "features", "pricing",
                   "notifications", "new", "organizations", "sponsors", "topics", "search", "about", "site"}
# Paths on claude.ai / claude.com that are deliverables (anything else: settings, onboarding, docs...).
CLAUDE_DELIVERABLE = re.compile(r"^/(artifact|artifacts|public|share|chat|project|code)/", re.I)

# Tool names (last segment after "__") whose result can hold a deliverable link...
PRODUCER_TOOL = re.compile(r"publish|deploy|share|create|upload|send_?user_?file|preview|batch|^update$|"
                           r"edit_version|copy_file", re.I)
# ...unless the name says it only reads.
READ_ONLY_TOOL = re.compile(r"^(get|list|read|search|query|describe|guide|find)_?|documentation|^(Read|Grep|Glob|"
                            r"WebFetch|WebSearch|ToolSearch|TaskGet|TaskList)$", re.I)
# Shell commands that create, publish or serve something.
PRODUCER_CMD = re.compile(
    r"\bgh\s+(pr|release)\b|\bgh\s+api\b[^|;&\n]*\b(pulls|releases|deployments)\b|\bvercel\b|\bnetlify\b|"
    r"\bwrangler\b|\bfirebase\s+(deploy|serve|hosting)|\bfly(ctl)?\s+deploy|\brailway\s+up|\bsurge\b|\bngrok\b|"
    r"\bcloudflared\b|\b(npm|pnpm|yarn|bun)\s+(run\s+)?(dev|start|preview|serve|deploy)\b|"
    r"\bnpx\s+(vite|next|serve|http-server)\b|\bnext\s+(dev|start)\b|\bvite\b|\bhttp\.server\b|"
    r"\bflask\s+run\b|\buvicorn\b|\brails\s+s(erver)?\b|\bdocker\s+compose\s+up\b|\bdocker\s+run\b", re.I)
FILE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")

CATEGORY_ORDER = [
    "Artefact / document Claude",
    "Déploiement / preview",
    "Pull request",
    "Release",
    "GitHub (dépôt, branche, commit)",
    "Serveur local (accessible seulement depuis la machine qui l'exécute)",
    "Session Claude Code",
    "Autre lien",
]


def classify(url):
    """Return (category, canonical_url) for a deliverable-shaped URL, or (None, url) for noise."""
    m = re.match(r"^(https?)://([^/?#]+)([^?#]*)(.*)$", url)
    if not m:
        return None, url
    host, path = m.group(2).lower(), m.group(3)
    if NOISE_HOSTS.match(host):
        return None, url
    if LOCAL_HOST.match(host):
        return CATEGORY_ORDER[5], url
    if host.endswith("claude.ai") or host.endswith("claude.com"):
        if not CLAUDE_DELIVERABLE.match(path):
            return None, url
        return (CATEGORY_ORDER[6] if path.startswith("/code/") else CATEGORY_ORDER[0]), url
    if host in ("github.com", "www.github.com"):
        seg = [x for x in path.split("/") if x]
        if len(seg) < 2 or seg[0].lower() in GITHUB_RESERVED:
            return None, url
        seg[1] = re.sub(r"\.git$", "", seg[1])
        repo = f"https://github.com/{seg[0]}/{seg[1]}"
        kind = seg[2] if len(seg) > 2 else ""
        if kind == "pull":
            if len(seg) > 3 and seg[3].isdigit():
                return CATEGORY_ORDER[2], f"{repo}/pull/{seg[3]}"
            return None, url                          # /pull/new/<branch>: a form, not a PR
        if kind == "releases":
            if len(seg) > 3 and seg[3] in ("new", "edit"):
                return None, url                      # forms, not deliverables
            return CATEGORY_ORDER[3], f"https://github.com/{'/'.join(seg)}"
        if kind in ("", "tree", "compare", "commit", "blob", "issues", "actions"):
            return CATEGORY_ORDER[4], (repo if not kind else f"https://github.com/{'/'.join(seg)}")
        return None, url
    if DEPLOY_HOSTS.search(host):
        return CATEGORY_ORDER[1], url
    return CATEGORY_ORDER[7], url


def urls_in(text):
    return [u.rstrip(".,;:!?*_'\")") for u in URL_RE.findall(text or "")]


HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?")


def command_head(cmd):
    """The shell command without its heredoc bodies (inline scripts, file contents, test data)."""
    kept, end = [], None
    for line in cmd.splitlines():
        if end is not None:
            if line.strip() == end:
                end = None
            continue
        kept.append(line)
        m = HEREDOC.search(line)
        if m:
            end = m.group(1)
    return "\n".join(kept)


def is_producer(name, inp):
    """Does this tool call create, publish or serve something whose links are worth listing?"""
    if name == "Bash":
        head = command_head(str(inp.get("command", "")))
        return "session_timeline.py" not in head and bool(PRODUCER_CMD.search(head))
    short = name.split("__")[-1]
    return bool(PRODUCER_TOOL.search(short)) and not READ_ONLY_TOOL.search(short)


def source_label(name, inp):
    if name == "Bash":
        what = inp.get("description") or command_head(str(inp.get("command", "")))
        return f"résultat de Bash : {cut(' '.join(str(what).split()), 70)}"
    return f"résultat de {name}"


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

    def add_link(url, cat, ts, source):
        if url in links:
            links[url][2] = ts
        else:
            links[url] = [cat, ts, ts, source]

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
                if not is_producer(name, inp):
                    continue
                for u in urls_in(result_text(b)):
                    cat, canon = classify(u)
                    # A shell command's output is full of incidental URLs: keep only deliverable-shaped ones.
                    if cat and not (name == "Bash" and cat == CATEGORY_ORDER[7]):
                        add_link(canon, cat, ts, source_label(name, inp))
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
                        cat, canon = classify(u)
                        if cat:
                            add_link(canon, cat, ts, "cité par Claude")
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
        for cat in sorted(by_cat, key=CATEGORY_ORDER.index):
            items = by_cat[cat]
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
    if hasattr(signal, "SIGPIPE"):  # quiet exit when piped into head/less
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    main()
