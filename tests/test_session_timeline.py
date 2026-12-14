"""Tests de l'inventaire des liens de session_timeline.py.

Lancer : python3 -m unittest discover -s tests
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "catch-up", "scripts", "session_timeline.py")


def tool_use(i, name, inp, ts):
    return {"type": "assistant", "timestamp": ts, "message": {"content": [
        {"type": "tool_use", "id": i, "name": name, "input": inp}]}}


def tool_result(i, text, ts):
    return {"type": "user", "timestamp": ts, "message": {"content": [
        {"type": "tool_result", "tool_use_id": i, "content": [{"type": "text", "text": text}]}]}}


def said(text, ts):
    return {"type": "assistant", "timestamp": ts, "message": {"content": [{"type": "text", "text": text}]}}


TRANSCRIPT = [
    {"type": "user", "timestamp": "2026-12-10T10:00:00Z", "message": {"role": "user", "content": "Fais un dashboard"}},
    # Livrables réels
    tool_use("a", "mcp__claude-artifacts__publish_version", {"title": "Dash"}, "2026-12-10T10:01:00Z"),
    tool_result("a", '{"url":"https://claude.ai/artifact/1234-abcd","version":"v2"}', "2026-12-10T10:01:05Z"),
    tool_use("b", "Bash", {"command": "npm install && npm run dev", "description": "Start dev server"},
             "2026-12-10T10:02:00Z"),
    tool_result("b", "see https://registry.npmjs.org/x and https://vitejs.dev/guide\n  Local: http://localhost:5173/",
                "2026-12-10T10:02:05Z"),
    tool_use("c", "Bash", {"command": "cat > b.md <<'EOF'\nbody https://github.com/x/y/pull/99\nEOF\n"
                                      "gh api repos/o/r/pulls -F body=@b.md --jq .html_url"}, "2026-12-10T10:03:00Z"),
    tool_result("c", "https://github.com/o/r/pull/7.diff https://github.com/o/r/pull/7 https://github.com/someone",
                "2026-12-10T10:03:05Z"),
    said("Déployé sur https://mon-app.vercel.app. Exemple : https://example.com/foo", "2026-12-10T10:04:00Z"),
    # Bruit à écarter
    tool_use("d", "Bash", {"command": "python3 - t.jsonl <<'PY'\nL=['gh api repos/z/z/pulls', "
                                      "'https://github.com/z/z/pull/1']\nPY\npython3 check.py"},
             "2026-12-10T10:05:00Z"),
    tool_result("d", "https://github.com/z/z/pull/1 http://localhost:9999/ https://claude.ai/artifact/fixture",
                "2026-12-10T10:05:05Z"),
    tool_use("e", "Bash", {"command": "python3 catch-up/scripts/session_timeline.py --links-only"},
             "2026-12-10T10:06:00Z"),
    tool_result("e", "- https://github.com/o/r/pull/12345", "2026-12-10T10:06:05Z"),
    tool_use("f", "mcp__claude-code-remote__read_documentation", {"topic": "github.access"}, "2026-12-10T10:07:00Z"),
    tool_result("f", "connect at https://claude.ai/connect-github", "2026-12-10T10:07:05Z"),
    tool_use("g", "Bash", {"command": "curl -sL https://raw.githubusercontent.com/a/b/HEAD/SKILL.md"},
             "2026-12-10T10:08:00Z"),
    tool_result("g", "from https://github.com/openai/skills/tree/main/skills", "2026-12-10T10:08:05Z"),
    tool_use("h", "Bash", {"command": "git push -u origin feat"}, "2026-12-10T10:09:00Z"),
    tool_result("h", "remote: https://github.com/o/r/pull/new/feat", "2026-12-10T10:09:05Z"),
    said("Ouvre https://github.com/o/r/releases/new?tag=v1&body=x puis https://github.com/o/r/releases/tag/v1",
         "2026-12-10T10:10:00Z"),
]


class LinkInventoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            f.write("\n".join(json.dumps(x) for x in TRANSCRIPT))
        cls.out = subprocess.run([sys.executable, SCRIPT, "--file", f.name, "--links-only"],
                                 capture_output=True, text=True, check=True).stdout
        os.unlink(f.name)
        cls.urls = {line.split()[1] for line in cls.out.splitlines() if line.startswith("- http")}

    def test_keeps_real_deliverables(self):
        for url in ["https://claude.ai/artifact/1234-abcd", "http://localhost:5173/", "https://github.com/o/r/pull/7",
                    "https://mon-app.vercel.app", "https://github.com/o/r/releases/tag/v1"]:
            self.assertIn(url, self.urls)

    def test_drops_noise(self):
        self.assertEqual(self.urls, {
            "https://claude.ai/artifact/1234-abcd", "http://localhost:5173/", "https://github.com/o/r/pull/7",
            "https://mon-app.vercel.app", "https://github.com/o/r/releases/tag/v1"}, self.out)

    def test_categories_in_order(self):
        heads = [line for line in self.out.splitlines() if line.startswith("## ")]
        self.assertEqual(heads, ["## Artefact / document Claude", "## Déploiement / preview", "## Pull request",
                                 "## Release",
                                 "## Serveur local (accessible seulement depuis la machine qui l'exécute)"])


if __name__ == "__main__":
    unittest.main()
