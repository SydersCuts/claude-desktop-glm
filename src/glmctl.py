"""Command-line helper used by the installer and the two macOS apps.

  glmctl.py save-key FILE   store the key read from FILE in Keychain, then delete FILE
  glmctl.py models          list GLM model ids the key can see
  glmctl.py set-model ID    model used by the ask_glm tool
  glmctl.py test            send a one-word prompt to Z.ai
  glmctl.py apply           write the Z.ai gateway into the Claude app's third-party settings
  glmctl.py lang [CODE]     show or set the language (en, pt-BR, es)
  glmctl.py strings         print the UI strings for the current language as JSON
  glmctl.py hook on|off     add or remove the handoff hook in ~/.claude/settings.json
  glmctl.py mcp on|off      register or remove the ask_glm MCP server
"""
import json
import os
import subprocess
import sys
import uuid

import common
import zai
from common import UserError, read_json, t, write_json

HOME = os.path.expanduser("~")
APP_SUPPORT = os.path.join(HOME, "Library", "Application Support")
CONFIG_LIBRARY = os.path.join(APP_SUPPORT, "Claude-3p", "configLibrary")
DESKTOP_CONFIG = os.path.join(APP_SUPPORT, "Claude", "claude_desktop_config.json")
CLAUDE_SETTINGS = os.path.join(HOME, ".claude", "settings.json")
CLAUDE_JSON = os.path.join(HOME, ".claude.json")
ENTRY_NAME = "GLM (Z.ai)"
SRC = os.path.join(common.ROOT, "src")
HANDOFF = os.path.join(SRC, "handoff.py")
SERVER = os.path.join(SRC, "mcp_server.py")

# The app rejects model ids that look like another vendor's ("glm-…"), while Z.ai's
# Anthropic endpoint accepts Claude ids and answers with GLM. So the picker gets
# Claude ids with GLM labels.
APP_MODELS = [
    ("claude-opus-5-5", "opus", "label.default"),
    ("claude-sonnet-5-5", "sonnet", "label.medium"),
    ("claude-haiku-5-5", "haiku", "label.fast"),
]


def save_key(path):
    try:
        with open(path, encoding="utf-8") as f:
            key = f.read().strip()
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    if not key:
        raise UserError(t("err.empty_key"))

    def quote(s):
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

    # `security -i` reads the command from stdin, so the key never shows up in `ps`.
    command = "add-generic-password -U -a %s -s %s -l %s -w %s\n" % (
        quote(os.environ.get("USER", "")), quote(common.KEYCHAIN_SERVICE), quote("Z.ai API key"), quote(key))
    r = subprocess.run(["/usr/bin/security", "-i"], input=command, capture_output=True, text=True, timeout=60)
    if r.returncode != 0 or "error" in (r.stderr or "").lower():
        raise UserError(t("err.keychain", error=(r.stderr or "").strip()[:200]))


def app_models():
    custom = common.load_config().get("app_models")
    if isinstance(custom, list) and custom:
        return custom
    models = []
    for name, tier, label in APP_MODELS:
        models.append({"name": name, "labelOverride": t(label),
                       "anthropicFamilyTier": tier, "isFamilyDefault": True})
    return models


def apply():
    key = common.read_key()
    if not key:
        raise UserError(t("err.no_key"))
    meta_path = os.path.join(CONFIG_LIBRARY, "_meta.json")
    meta = read_json(meta_path)
    entries = meta.get("entries") if isinstance(meta.get("entries"), list) else []
    entry = next((e for e in entries if isinstance(e, dict) and e.get("name") == ENTRY_NAME), None)
    if entry is None:
        entry = {"id": str(uuid.uuid4()), "name": ENTRY_NAME}
        entries.append(entry)
    entry_path = os.path.join(CONFIG_LIBRARY, entry["id"] + ".json")
    cfg = read_json(entry_path)
    cfg.update({
        "inferenceProvider": "gateway",
        "inferenceGatewayBaseUrl": common.base_url(),
        "inferenceCredentialKind": "static",
        "inferenceGatewayApiKey": key,
        "inferenceGatewayAuthScheme": "bearer",
        "inferenceModels": app_models(),
    })
    write_json(entry_path, cfg)
    meta["entries"] = entries
    meta["appliedId"] = entry["id"]
    write_json(meta_path, meta)


def set_language(code):
    lang = common.match_language(code)
    if not lang:
        raise UserError(t("lang.unknown", available=", ".join(common.LANGUAGES)))
    cfg = common.load_config()
    cfg["lang"] = lang
    common.save_config(cfg)
    common._strings = None
    return lang


def python():
    return os.environ.get("CDG_PYTHON") or sys.executable or "/usr/bin/python3"


def is_ours(command):
    return isinstance(command, str) and HANDOFF in command


def hook(on):
    if not on and not os.path.exists(CLAUDE_SETTINGS):
        return
    settings = read_json(CLAUDE_SETTINGS)
    hooks = settings.get("hooks") if isinstance(settings.get("hooks"), dict) else {}
    groups = []
    for group in hooks.get("SessionStart") or []:
        if not isinstance(group, dict):
            groups.append(group)
            continue
        kept = [h for h in group.get("hooks") or [] if not (isinstance(h, dict) and is_ours(h.get("command")))]
        if kept:
            groups.append(dict(group, hooks=kept))
    if on:
        groups.append({"matcher": "startup|clear", "hooks": [{
            "type": "command", "command": '"%s" "%s"' % (python(), HANDOFF), "timeout": 15}]})
    if groups:
        hooks["SessionStart"] = groups
    else:
        hooks.pop("SessionStart", None)
    if hooks:
        settings["hooks"] = hooks
    else:
        settings.pop("hooks", None)
    write_json(CLAUDE_SETTINGS, settings)


def _set_server(path, on, entry):
    if not on and not os.path.exists(path):
        return
    data = read_json(path)
    servers = data.get("mcpServers") if isinstance(data.get("mcpServers"), dict) else {}
    for name in [n for n, s in servers.items() if isinstance(s, dict) and SERVER in (s.get("args") or [])]:
        del servers[name]
    if on:
        name = "glm" if "glm" not in servers else "glm-zai"
        servers[name] = entry
    data["mcpServers"] = servers
    write_json(path, data)


def mcp(on):
    base = {"command": python(), "args": [SERVER]}
    _set_server(DESKTOP_CONFIG, on, base)
    _set_server(CLAUDE_JSON, on, dict(base, type="stdio", env={}))


def main(argv):
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    if cmd == "save-key" and len(args) == 1:
        save_key(args[0])
        print("ok")
    elif cmd == "models":
        print("\n".join(zai.list_models()))
    elif cmd == "set-model" and len(args) == 1:
        cfg = common.load_config()
        cfg["model"] = args[0].strip()
        cfg.setdefault("base_url", common.DEFAULT_BASE_URL)
        common.save_config(cfg)
        print("ok")
    elif cmd == "test":
        print(zai.ask("Reply with just: ok", max_tokens=50))
    elif cmd == "apply":
        apply()
        print("ok")
    elif cmd == "lang":
        print(t("lang.set", lang=set_language(args[0])) if args else common.language())
    elif cmd == "strings":
        print(json.dumps(common.strings(), ensure_ascii=False))
    elif cmd == "t" and args:
        print(t(args[0], **dict(a.split("=", 1) for a in args[1:])))
    elif cmd in ("hook", "mcp") and args in (["on"], ["off"]):
        (hook if cmd == "hook" else mcp)(args[0] == "on")
        print("ok")
    else:
        sys.stderr.write(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except UserError as e:
        sys.stderr.write(str(e) + "\n")
        sys.exit(1)
