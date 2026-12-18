import json
import os
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.path.expanduser("~/.config/claude-desktop-glm")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
KEYCHAIN_SERVICE = os.environ.get("CDG_KEYCHAIN_SERVICE", "claude-desktop-glm")
DEFAULT_BASE_URL = "https://api.z.ai/api/anthropic"
LANGUAGES = ("en", "pt-BR", "es")


class UserError(Exception):
    """An error whose message is meant for the person, already translated."""


def read_json(path):
    """Parse a JSON object. A missing file gives {}; a broken one raises UserError."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    except ValueError:
        raise UserError(t("err.unreadable", file=path))
    if not isinstance(data, dict):
        raise UserError(t("err.unexpected", file=path))
    return data


def write_json(path, data):
    """Atomic write. The temp file is created 0600 next to the target."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def load_config():
    try:
        return read_json(CONFIG_FILE)
    except UserError:
        return {}


def save_config(cfg):
    write_json(CONFIG_FILE, cfg)


def base_url(cfg=None):
    cfg = load_config() if cfg is None else cfg
    url = (os.environ.get("GLM_BASE_URL") or cfg.get("base_url") or DEFAULT_BASE_URL).rstrip("/")
    return url[:-3] if url.endswith("/v1") else url


def read_key():
    key = os.environ.get("GLM_API_KEY", "").strip()
    if key:
        return key
    try:
        r = subprocess.run(
            ["/usr/bin/security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-w"],
            capture_output=True, text=True, timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def _system_language():
    try:
        out = subprocess.run(["/usr/bin/defaults", "read", "-g", "AppleLanguages"],
                             capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    for line in out.splitlines():
        line = line.strip().strip('",()')
        if line:
            return line
    return ""


def match_language(code):
    code = (code or "").replace("_", "-").lower()
    if not code:
        return None
    for lang in LANGUAGES:
        if code == lang.lower():
            return lang
    for lang in LANGUAGES:
        if code.split("-")[0] == lang.split("-")[0].lower():
            return lang
    return None


def language():
    for source in (os.environ.get("CDG_LANG"), load_config().get("lang"), _system_language()):
        lang = match_language(source)
        if lang:
            return lang
    return "en"


_strings = None


def strings():
    global _strings
    if _strings is None:
        _strings = {}
        for lang in ("en", language()):
            try:
                with open(os.path.join(ROOT, "locales", lang + ".json"), encoding="utf-8") as f:
                    _strings.update(json.load(f))
            except (OSError, ValueError):
                pass
    return _strings


def t(key, **values):
    text = strings().get(key, key)
    return text.format(**values) if values else text
