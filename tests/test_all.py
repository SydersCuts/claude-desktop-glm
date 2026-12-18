"""Run with: python3 -m unittest discover tests

Everything runs against a throwaway HOME, so nothing on the real machine changes.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="cdg-test-")
        self.addCleanup(shutil.rmtree, self.home, True)
        self.env = dict(os.environ, HOME=self.home, CDG_LANG="en", GLM_API_KEY="test-key")
        self.env.pop("CLAUDE_CODE_ENTRYPOINT", None)
        self.env.pop("ANTHROPIC_BASE_URL", None)

    def path(self, *parts):
        return os.path.join(self.home, *parts)

    def run_py(self, script, *args, stdin="", env=None):
        return subprocess.run([sys.executable, os.path.join(SRC, script), *args], input=stdin,
                              capture_output=True, text=True, env=env or self.env, timeout=60)

    def write(self, path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(data if isinstance(data, str) else json.dumps(data))

    def read(self, path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)


class Handoff(Sandbox):
    def transcript(self, name, entrypoint, text, age=0):
        folder = self.path(".claude", "projects", "-work-site")
        lines = [
            {"type": "user", "cwd": "/work/site", "entrypoint": entrypoint, "timestamp": "2026-01-01T10:00:00Z",
             "message": {"role": "user", "content": "question about " + text}},
            {"type": "assistant", "cwd": "/work/site", "entrypoint": entrypoint, "timestamp": "2026-01-01T10:00:05Z",
             "message": {"id": "msg_x", "model": "claude-opus-5-5", "content": [{"type": "text", "text": "answer " + text}]}},
        ]
        path = os.path.join(folder, name + ".jsonl")
        self.write(path, "\n".join(json.dumps(x) for x in lines) + "\n")
        when = time.time() - age
        os.utime(path, (when, when))
        return path

    def hook(self, entrypoint):
        env = dict(self.env, CLAUDE_CODE_ENTRYPOINT=entrypoint)
        event = {"session_id": "new", "source": "startup", "cwd": "/work/site",
                 "transcript_path": self.path(".claude", "projects", "-work-site", "new.jsonl")}
        out = self.run_py("handoff.py", stdin=json.dumps(event), env=env).stdout.strip()
        return json.loads(out)["hookSpecificOutput"]["additionalContext"] if out else None

    def test_claude_after_glm_gets_context(self):
        self.transcript("old", "claude-desktop-3p", "banana")
        ctx = self.hook("claude-desktop")
        self.assertIn("ran in GLM mode", ctx)
        self.assertIn("answer banana", ctx)

    def test_glm_after_claude_gets_context(self):
        self.transcript("old", "claude-desktop", "apple")
        self.assertIn("answer apple", self.hook("claude-desktop-3p"))

    def test_same_mode_does_nothing(self):
        self.transcript("old", "claude-desktop", "apple")
        self.assertIsNone(self.hook("claude-desktop"))

    def test_only_latest_transcript_counts(self):
        self.transcript("older", "claude-desktop-3p", "old", age=3600)
        self.transcript("newer", "claude-desktop", "new")
        self.assertIsNone(self.hook("claude-desktop"))

    def test_garbage_input_is_silent(self):
        r = self.run_py("handoff.py", stdin="not json")
        self.assertEqual((r.returncode, r.stdout), (0, ""))


class Apply(Sandbox):
    def library(self, *parts):
        return self.path("Library", "Application Support", "Claude-3p", "configLibrary", *parts)

    def test_creates_entry_and_selects_it(self):
        r = self.run_py("glmctl.py", "apply")
        self.assertEqual(r.returncode, 0, r.stderr)
        meta = self.read(self.library("_meta.json"))
        entry = self.read(self.library(meta["appliedId"] + ".json"))
        self.assertEqual(entry["inferenceGatewayApiKey"], "test-key")
        self.assertEqual([m["name"] for m in entry["inferenceModels"]],
                         ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"])
        self.assertEqual(oct(os.stat(self.library("_meta.json")).st_mode & 0o777), "0o600")

    def test_keeps_other_entries_and_fields(self):
        self.write(self.library("_meta.json"), {"appliedId": "a", "entries": [{"id": "a", "name": "Default"}], "x": 1})
        self.run_py("glmctl.py", "apply")
        meta = self.read(self.library("_meta.json"))
        entry_id = meta["appliedId"]
        self.write(self.library(entry_id + ".json"), dict(self.read(self.library(entry_id + ".json")), extra=True))
        self.run_py("glmctl.py", "apply")
        meta = self.read(self.library("_meta.json"))
        self.assertEqual(meta["x"], 1)
        self.assertEqual(len(meta["entries"]), 2)
        self.assertTrue(self.read(self.library(entry_id + ".json"))["extra"])

    def test_broken_file_is_left_alone(self):
        self.write(self.library("_meta.json"), "{broken")
        r = self.run_py("glmctl.py", "apply")
        self.assertEqual(r.returncode, 1)
        with open(self.library("_meta.json")) as f:
            self.assertEqual(f.read(), "{broken")

    def test_language_changes_labels(self):
        env = dict(self.env, CDG_LANG="pt-BR")
        self.run_py("glmctl.py", "apply", env=env)
        meta = self.read(self.library("_meta.json"))
        labels = [m["labelOverride"] for m in self.read(self.library(meta["appliedId"] + ".json"))["inferenceModels"]]
        self.assertEqual(labels[2], "GLM (Z.ai) rápido")

    def test_custom_model_names(self):
        custom = [{"name": "claude-new-id", "labelOverride": "GLM", "anthropicFamilyTier": "opus"}]
        self.write(self.path(".config", "claude-desktop-glm", "config.json"), {"app_models": custom})
        self.run_py("glmctl.py", "apply")
        meta = self.read(self.library("_meta.json"))
        self.assertEqual(self.read(self.library(meta["appliedId"] + ".json"))["inferenceModels"], custom)


class Install(Sandbox):
    def test_hook_on_off_keeps_other_hooks(self):
        other = {"matcher": "startup", "hooks": [{"type": "command", "command": "echo hi"}]}
        self.write(self.path(".claude", "settings.json"), {"model": "x", "hooks": {"SessionStart": [other]}})
        self.run_py("glmctl.py", "hook", "on")
        self.run_py("glmctl.py", "hook", "on")
        groups = self.read(self.path(".claude", "settings.json"))["hooks"]["SessionStart"]
        self.assertEqual(len(groups), 2)
        self.run_py("glmctl.py", "hook", "off")
        settings = self.read(self.path(".claude", "settings.json"))
        self.assertEqual(settings, {"model": "x", "hooks": {"SessionStart": [other]}})

    def test_mcp_on_off(self):
        self.write(self.path(".claude.json"), {"mcpServers": {"other": {"command": "x"}}, "keep": 1})
        self.run_py("glmctl.py", "mcp", "on")
        data = self.read(self.path(".claude.json"))
        self.assertIn("glm", data["mcpServers"])
        self.assertTrue(os.path.exists(self.path("Library", "Application Support", "Claude", "claude_desktop_config.json")))
        self.run_py("glmctl.py", "mcp", "off")
        self.assertEqual(self.read(self.path(".claude.json")), {"mcpServers": {"other": {"command": "x"}}, "keep": 1})

    def test_language_setting(self):
        env = dict(self.env)
        env.pop("CDG_LANG")
        self.assertEqual(self.run_py("glmctl.py", "lang", "es", env=env).returncode, 0)
        self.assertEqual(self.run_py("glmctl.py", "lang", env=env).stdout.strip(), "es")
        self.assertEqual(self.run_py("glmctl.py", "lang", "xx", env=env).returncode, 1)


class Locales(unittest.TestCase):
    def test_every_language_has_every_key(self):
        def load(name):
            with open(os.path.join(ROOT, "locales", name), encoding="utf-8") as f:
                return json.load(f)
        english = load("en.json")
        for name in os.listdir(os.path.join(ROOT, "locales")):
            self.assertEqual(set(load(name)), set(english), name)


class Server(Sandbox):
    def test_refuses_credential_files(self):
        sys.path.insert(0, SRC)
        import zai
        from common import UserError
        for path in ("~/.ssh/id_ed25519", "/x/.env", "/x/.env.local", "/x/cert.pem", "/x/.aws/credentials"):
            with self.assertRaises(UserError, msg=path):
                zai.build_prompt("q", files=[path])

    def test_lists_tool(self):
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
        out = self.run_py("mcp_server.py", stdin="\n".join(json.dumps(m) for m in msgs) + "\n").stdout
        replies = [json.loads(line) for line in out.splitlines()]
        self.assertEqual(replies[1]["result"]["tools"][0]["name"], "ask_glm")


@unittest.skipUnless(shutil.which("osascript"), "needs macOS")
class Switch(Sandbox):
    def flip(self, path):
        env = dict(self.env, CDG_SWITCH_FILE=path)
        return subprocess.run(["osascript", "-l", "JavaScript", os.path.join(ROOT, "apps", "switch.js")],
                              capture_output=True, text=True, env=env, timeout=60)

    def test_flips_and_keeps_preferences(self):
        path = self.path("Claude-3p", "claude_desktop_config.json")
        self.write(path, {"deploymentMode": "1p", "preferences": {"a": 1}})
        self.assertIn("1p -> 3p", self.flip(path).stdout)
        self.assertEqual(self.read(path), {"deploymentMode": "3p", "preferences": {"a": 1}})
        self.assertIn("3p -> 1p", self.flip(path).stdout)

    def test_broken_file_is_left_alone(self):
        path = self.path("Claude-3p", "claude_desktop_config.json")
        self.write(path, "[1, 2]")
        self.assertNotEqual(self.flip(path).returncode, 0)
        with open(path) as f:
            self.assertEqual(f.read(), "[1, 2]")


if __name__ == "__main__":
    unittest.main()
