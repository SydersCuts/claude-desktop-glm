"""Minimal client for Z.ai's Anthropic-compatible endpoint."""
import json
import os
import re
import urllib.error
import urllib.request

from common import UserError, base_url, load_config, read_key, t

MAX_FILE_BYTES = 400_000
TIMEOUT = 300

# Paths that usually hold secrets. ask() refuses to upload them even if the model asks.
SENSITIVE = re.compile(
    r"(^|/)(\.ssh|\.gnupg|\.aws|\.config/gcloud|\.kube|Keychains)(/|$)"
    r"|(^|/)(\.netrc|\.npmrc|\.pypirc|\.git-credentials|\.claude\.json|\.env(\.[^/]*)?"
    r"|id_[a-z0-9]+|[^/]*\.(pem|key|p12|pfx)|credentials[^/]*|secrets?[^/]*)$",
    re.I,
)


def build_prompt(question, context="", files=()):
    parts = []
    if context.strip():
        parts.append("<context>\n%s\n</context>" % context.strip())
    for path in files:
        path = os.path.realpath(os.path.expanduser(str(path)))
        if SENSITIVE.search(path):
            raise UserError(t("err.sensitive", file=path))
        try:
            with open(path, "rb") as f:
                data = f.read(MAX_FILE_BYTES + 1)
        except OSError as e:
            raise UserError(t("err.read_file", file=path, error=e.strerror or e))
        text = data[:MAX_FILE_BYTES].decode("utf-8", errors="replace")
        if len(data) > MAX_FILE_BYTES:
            text += "\n" + t("mcp.file_cut")
        parts.append('<file path="%s">\n%s\n</file>' % (path, text))
    parts.append(question.strip())
    return "\n\n".join(p for p in parts if p)


def _hint(code, detail, model):
    low = detail.lower()
    if code in (401, 403):
        return t("hint.auth")
    if "1113" in detail or "balance" in low:
        return t("hint.balance", model=model)
    if code == 404 or "model" in low:
        return t("hint.model", model=model)
    if code == 429:
        return t("hint.rate")
    return ""


def ask(question, context="", files=(), system="", model="", max_tokens=8192):
    cfg = load_config()
    key = read_key()
    if not key:
        raise UserError(t("err.no_key"))
    model = (model or os.environ.get("GLM_MODEL") or cfg.get("model") or "").strip()
    if not model:
        raise UserError(t("err.no_model"))
    url = base_url(cfg)
    body = {
        "model": model,
        "max_tokens": int(max_tokens),
        "messages": [{"role": "user", "content": build_prompt(question, context, files)}],
    }
    if system:
        body["system"] = system
    req = urllib.request.Request(
        url + "/v1/messages",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "content-type": "application/json",
            "anthropic-version": "2023-06-01",
            "authorization": "Bearer " + key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            resp = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")[:1500]
        raise UserError(t("err.http", code=e.code, hint=_hint(e.code, detail, model), detail=detail))
    except urllib.error.URLError as e:
        raise UserError(t("err.network", url=url, error=e.reason))

    text = "\n".join(b.get("text", "") for b in resp.get("content", []) if b.get("type") == "text").strip()
    usage = resp.get("usage") or {}
    footer = t("mcp.footer", model=resp.get("model") or model,
               input=usage.get("input_tokens", "?"), output=usage.get("output_tokens", "?"))
    if resp.get("stop_reason") == "max_tokens":
        footer += t("mcp.footer_cut")
    return "%s\n\n[%s]" % (text or t("mcp.empty"), footer)


def list_models():
    key = read_key()
    if not key:
        raise UserError(t("err.no_key"))
    headers = {"authorization": "Bearer " + key, "anthropic-version": "2023-06-01"}
    ids = []
    for url in (base_url() + "/v1/models", "https://api.z.ai/api/paas/v4/models"):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
                data = json.load(r)
        except (OSError, ValueError):
            continue
        for m in data.get("data") or []:
            mid = str(m.get("id") or "").strip()
            if mid.lower().startswith("glm") and mid not in ids:
                ids.append(mid)
        if ids:
            break
    return sorted(ids, reverse=True)
