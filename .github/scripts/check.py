#!/usr/bin/env python3
"""Checks, builds and describes a skill repository that follows the new-skill standard.

Managed by new-skill (https://github.com/alexisjamet/new-skill): do not edit by hand,
run `/new-skill update` to refresh it.

  python3 .github/scripts/check.py                 check the repository
  python3 .github/scripts/check.py --base main     also check the version bump against a branch
  python3 .github/scripts/check.py --build dist    write one <skill>.zip per skill, for claude.ai
  python3 .github/scripts/check.py --notes 1.2.0   print the CHANGELOG section of a version

Standard library only; PyYAML, when installed, adds a strict parse of every frontmatter.
"""
import argparse
import json
import os
import re
import stat
import subprocess
import sys
import zipfile

SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
CHANGELOG_HEADING = re.compile(r"^## (\d+\.\d+\.\d+) [—–-] (\d{4}-\d{2}-\d{2})\s*$", re.M)
PLACEHOLDER = re.compile(r"^(?:- |\| )?TODO\b", re.M)
REPO_URL = re.compile(r"^https://github\.com/([A-Za-z0-9-]+)/([A-Za-z0-9._-]+?)(?:\.git)?/?$")
CI = os.environ.get("GITHUB_ACTIONS") == "true"

try:
    import yaml

    class StrictLoader(yaml.SafeLoader):
        """SafeLoader that refuses a key given twice, as the installers' parsers do."""

        def construct_mapping(self, node, deep=False):
            seen = set()
            for key_node, _ in node.value:
                key = self.construct_object(key_node, deep=deep)
                if key in seen:
                    raise yaml.constructor.ConstructorError(None, None, f"duplicate key {key!r}", key_node.start_mark)
                seen.add(key)
            return super().construct_mapping(node, deep)
except ImportError:
    yaml = None

errors, warnings = [], []


def error(path, message):
    errors.append((path, message))


def warn(path, message):
    warnings.append((path, message))


def read(root, path):
    with open(os.path.join(root, path), encoding="utf-8") as f:
        return f.read()


def load_json(root, path):
    try:
        return json.loads(read(root, path))
    except FileNotFoundError:
        error(path, "missing")
    except json.JSONDecodeError as e:
        error(path, f"invalid JSON: {e}")
    return None


def frontmatter(text):
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    return None if end < 0 else text[4:end]


def parse_frontmatter(block):
    if yaml is not None:
        data = yaml.load(block, Loader=StrictLoader)
        return data if isinstance(data, dict) else {}
    # Fallback without PyYAML: top-level "key: value" lines only.
    data = {}
    for line in block.splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m:
            value = m.group(2).strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            data[m.group(1)] = value
    return data


def version_tuple(v):
    return tuple(int(x) for x in v.split("."))


def check_placeholders(root, names):
    """The scaffold's TODO lines must be written before anything is released."""
    paths = ["README.md", ".claude-plugin/plugin.json", ".claude-plugin/marketplace.json"] + [f"skills/{n}/SKILL.md" for n in names]
    for path in paths:
        try:
            text = read(root, path)
        except FileNotFoundError:
            continue
        if PLACEHOLDER.search(text) or '"TODO' in text:
            error(path, "still holds a TODO from the scaffold")


def check_plugin(root):
    plugin = load_json(root, ".claude-plugin/plugin.json")
    if plugin is None:
        return None, None, None
    name, version = plugin.get("name", ""), plugin.get("version", "")
    if not KEBAB.match(name or ""):
        error(".claude-plugin/plugin.json", f"name {name!r} is not kebab-case")
    if not SEMVER.match(version or ""):
        error(".claude-plugin/plugin.json", f"version {version!r} is not X.Y.Z")
    for key in ("description", "license", "homepage", "repository"):
        if not plugin.get(key):
            error(".claude-plugin/plugin.json", f"{key} is missing")
    if not (plugin.get("author") or {}).get("name"):
        error(".claude-plugin/plugin.json", "author.name is missing")
    m = REPO_URL.match(plugin.get("repository") or "")
    if not m:
        error(".claude-plugin/plugin.json", "repository must be https://github.com/OWNER/REPO")
        return plugin, None, None
    return plugin, m.group(1), m.group(2)


def check_marketplace(root, plugin, repo):
    market = load_json(root, ".claude-plugin/marketplace.json")
    if market is None or plugin is None:
        return
    path = ".claude-plugin/marketplace.json"
    if repo and market.get("name") != repo:
        error(path, f"name must be the repository name, {repo!r} (it is the @marketplace part of the install command)")
    if not (market.get("owner") or {}).get("name"):
        error(path, "owner.name is missing")
    entries = [p for p in market.get("plugins", []) if p.get("name") == plugin.get("name")]
    if not entries:
        error(path, f"no entry in plugins[] for {plugin.get('name')!r}")
        return
    entry = entries[0]
    if entry.get("source") != "./":
        error(path, 'the plugin entry must have "source": "./"')
    if "version" in entry:
        error(path, "remove the plugin entry's version: plugin.json alone holds it, and a second copy drifts")
    if not entry.get("description"):
        warn(path, "the plugin entry has no description")


def check_skills(root, plugin_name):
    skills_dir = os.path.join(root, "skills")
    names = sorted(d for d in os.listdir(skills_dir) if os.path.isdir(os.path.join(skills_dir, d))) if os.path.isdir(skills_dir) else []
    if not names:
        error("skills/", "no skill folder")
    if plugin_name and plugin_name not in names:
        error("skills/", f"skills/{plugin_name}/ is missing: the main skill has the plugin's name")
    for name in names:
        path = f"skills/{name}/SKILL.md"
        try:
            text = read(root, path)
        except FileNotFoundError:
            error(path, "missing")
            continue
        block = frontmatter(text)
        if block is None:
            error(path, "no frontmatter between --- lines")
            continue
        try:
            data = parse_frontmatter(block)
        except Exception as e:  # yaml.YAMLError
            error(path, "frontmatter is not valid YAML: " + " ".join(str(e).split())[:200])
            continue
        if data.get("name") != name:
            error(path, f"name must be the folder name, {name!r}")
        if not KEBAB.match(name) or len(name) > 64:
            error(path, "name must be kebab-case, 64 characters at most")
        if "anthropic" in name or "claude" in name:
            error(path, "claude.ai refuses a skill name containing 'anthropic' or 'claude'")
        desc = data.get("description")
        if not isinstance(desc, str) or not desc.strip():
            error(path, "description is missing")
        else:
            if len(desc) > 1024:
                error(path, f"description is {len(desc)} characters, 1024 at most")
            if "<" in desc or ">" in desc:
                error(path, "description holds angle brackets, which claude.ai strips as XML tags")
            # Invocation (references/writing.md in new-skill): a user-invoked skill has a one-line,
            # human-facing description; a model-invoked one stays short, being loaded in every conversation.
            invocation = data.get("disable-model-invocation", False)
            if not isinstance(invocation, bool):
                error(path, "disable-model-invocation must be true or false")
            elif invocation and (len(desc) > 200 or "\n" in desc.strip()):
                error(path, f"user-invoked (disable-model-invocation: true): the description must be one line of 200 characters at most, not {len(desc)}")
            elif not invocation and len(desc) > 500:
                warn(path, f"model-invoked description of {len(desc)} characters: it is loaded in every conversation; "
                     "keep one trigger per branch and aim for 500 at most")
        if "allowed-tools" in data and not isinstance(data["allowed-tools"], str):
            error(path, "allowed-tools must be one space-separated string")
        lines = text.count("\n")
        if lines > 500:
            warn(path, f"{lines} lines: move details to files the skill reads when needed (500 lines at most is advised)")
    return names


def check_changelog(root, version):
    try:
        text = read(root, "CHANGELOG.md")
    except FileNotFoundError:
        error("CHANGELOG.md", "missing")
        return
    headings = CHANGELOG_HEADING.findall(text)
    if not headings:
        error("CHANGELOG.md", "no heading like '## 1.0.0 — 2026-01-31'")
        return
    if version and headings[0][0] != version:
        error("CHANGELOG.md", f"the first entry is {headings[0][0]}, the version in plugin.json is {version}")
    if version and not changelog_notes(text, version).strip():
        error("CHANGELOG.md", f"the {version} entry is empty")


def check_readme(root, name, owner, repo):
    try:
        text = read(root, "README.md")
    except FileNotFoundError:
        error("README.md", "missing")
        return
    for block in ("install", "release"):
        if not re.search(rf"<!-- skill-kit:{block} \w+ -->.*?<!-- /skill-kit:{block} -->", text, re.S):
            error("README.md", f"the managed {block} block is missing: run /new-skill update")
    if name and owner and repo:
        for needle in (f"--marketplace {owner}/{repo}", f"{name}@{repo}", f"npx skills@latest add {owner}/{repo}", f"github.com/{owner}/{repo}/releases/latest/download/{name}.zip"):
            if needle not in text:
                error("README.md", f"does not contain {needle!r}: run /new-skill update")


def check_other_yaml(root):
    if yaml is None:
        return
    for dirpath, _, files in os.walk(os.path.join(root, "evals")):
        for f in files:
            full = os.path.join(dirpath, f)
            rel = os.path.relpath(full, root)
            try:
                text = open(full, encoding="utf-8").read()
                if f.endswith((".yaml", ".yml")):
                    yaml.load(text, Loader=StrictLoader)
                elif f.endswith(".md") and frontmatter(text) is not None:
                    yaml.load(frontmatter(text), Loader=StrictLoader)
            except Exception as e:
                error(rel, "invalid YAML: " + " ".join(str(e).split())[:200])


def check_bump(root, base, version):
    def git(*args):
        return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)

    changed = git("diff", "--name-only", f"{base}...HEAD", "--", "skills")
    if changed.returncode != 0:
        warn("--base", f"cannot compare with {base}: {changed.stderr.strip()}")
        return
    if not changed.stdout.strip():
        return
    old = git("show", f"{base}:.claude-plugin/plugin.json")
    if old.returncode != 0:
        return  # first version
    try:
        old_version = json.loads(old.stdout).get("version", "0.0.0")
    except json.JSONDecodeError:
        return
    if version and SEMVER.match(version) and SEMVER.match(old_version) and version_tuple(version) <= version_tuple(old_version):
        files = ", ".join(changed.stdout.split()[:5])
        error(".claude-plugin/plugin.json", f"the skill changed ({files}) but the version is still {version}, not above {old_version} on {base}: "
              "plugin users only receive a change when the version goes up. Bump it and add a CHANGELOG entry.")


def changelog_notes(text, version):
    out, inside = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = bool(re.match(rf"^## {re.escape(version)} ", line))
            continue
        if inside:
            out.append(line)
    return "\n".join(out).strip() + "\n"


def build(root, dest, names):
    os.makedirs(dest, exist_ok=True)
    tracked = subprocess.run(["git", "-C", root, "ls-files", "-z", "skills"], capture_output=True, text=True)
    files = [f for f in tracked.stdout.split("\0") if f] if tracked.returncode == 0 else None
    for name in names:
        out = os.path.join(dest, f"{name}.zip")
        prefix = f"skills/{name}/"
        if files is None:
            members = [os.path.relpath(os.path.join(d, f), root) for d, _, fs in os.walk(os.path.join(root, prefix)) for f in fs]
        else:
            members = [f for f in files if f.startswith(prefix)]
        members = sorted(m for m in members if not os.path.basename(m) in (".DS_Store",) and "__pycache__" not in m)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for m in members:
                full = os.path.join(root, m)
                info = zipfile.ZipInfo(name + "/" + m[len(prefix):], date_time=(1980, 1, 1, 0, 0, 0))
                info.external_attr = (stat.S_IMODE(os.stat(full).st_mode) | stat.S_IFREG) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                with open(full, "rb") as f:
                    z.writestr(info, f.read())
        print(f"{out}: {len(members)} files, {name}/ at the top level")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    parser.add_argument("--base", help="branch or commit to compare the version with")
    parser.add_argument("--build", metavar="DIR", help="write one zip per skill into DIR")
    parser.add_argument("--notes", metavar="VERSION", help="print the CHANGELOG section of VERSION")
    args = parser.parse_args()
    root = os.path.abspath(args.root)

    if args.notes:
        sys.stdout.write(changelog_notes(read(root, "CHANGELOG.md"), args.notes))
        return 0

    if args.build:
        # Only the skills matter for the zips, which may be built from an old tag.
        names = check_skills(root, None)
        if errors:
            return report()
        build(root, args.build, names)
        return 0

    plugin, owner, repo = check_plugin(root)
    name = (plugin or {}).get("name")
    version = (plugin or {}).get("version")
    check_marketplace(root, plugin, repo)
    names = check_skills(root, name)
    check_placeholders(root, names)
    check_changelog(root, version)
    check_readme(root, name, owner, repo)
    check_other_yaml(root)
    if args.base:
        check_bump(root, args.base, version)
    if yaml is None:
        warn("check.py", "PyYAML is not installed: frontmatter was not parsed strictly (pip install pyyaml)")
    return report(name, version)


def report(name=None, version=None):
    for path, message in warnings:
        print(f"::warning file={path}::{message}" if CI else f"warning  {path}: {message}")
    for path, message in errors:
        print(f"::error file={path}::{message}" if CI else f"error    {path}: {message}")
    if errors:
        print(f"{len(errors)} error(s)")
        return 1
    print(f"ok: {name} {version}" if name else "ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
