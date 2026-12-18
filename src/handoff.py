"""SessionStart hook: carry the last conversation across Claude and GLM mode.

Both modes of the desktop app share ~/.claude (memory, CLAUDE.md, skills), but each
keeps its own chat list. When a session starts, look at the most recent transcript
for the same folder. If the other mode wrote it, inject its tail as context.

Never blocks a session: any failure exits quietly with no output.
"""
import glob
import json
import os
import re
import sys
import time
import urllib.parse

PROJECTS = os.environ.get("CDG_PROJECTS_DIR") or os.path.expanduser("~/.claude/projects")
WINDOW_FOLDER = 14 * 24 * 3600
WINDOW_NO_FOLDER = 24 * 3600
MAX_MESSAGES = 40
MAX_PER_MESSAGE = 2500
MAX_TOTAL = 24000

NOISE = re.compile(
    r"<(system-reminder|local-command-caveat|local-command-stdout|command-name|command-message|"
    r"command-args|side-sessions-event|task-notification)[^>]*>.*?</\1[^>]*>",
    re.S,
)


def provider_of(line):
    """Which backend wrote this transcript line.

    GLM mode runs under Claude model names, so the model field is useless here.
    The app tags third-party sessions with an entrypoint ending in -3p; older lines
    fall back to the message id format (Anthropic ids start with msg_01).
    """
    msg = line.get("message") or {}
    if str(msg.get("model") or "").startswith("<"):
        return None
    entry = line.get("entrypoint") or ""
    if entry.endswith("-3p"):
        return "glm"
    if entry.startswith("claude-desktop"):
        return "claude"
    mid = str(msg.get("id") or "")
    if mid.startswith("msg_01") or line.get("requestId"):
        return "claude"
    return "glm" if mid.startswith("msg_") else None


def current_provider():
    if os.environ.get("CLAUDE_CODE_ENTRYPOINT", "").endswith("-3p"):
        return "glm"
    host = (urllib.parse.urlsplit(os.environ.get("ANTHROPIC_BASE_URL", "")).hostname or "").lower()
    if host and not host.endswith("anthropic.com"):
        return "glm"
    return "claude"


def text_of(content):
    if isinstance(content, str):
        parts = [content]
    elif isinstance(content, list):
        parts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
    else:
        parts = []
    text = NOISE.sub("", "\n".join(parts)).strip()
    if text.startswith("[Request interrupted") or text == "Tool loaded.":
        return ""
    return text


def read_transcript(path):
    """Return (provider, cwd, [(role, text)], last_timestamp)."""
    provider, cwd, messages, when = None, None, [], None
    with open(path, encoding="utf-8", errors="replace") as f:
        for raw in f:
            try:
                line = json.loads(raw)
            except ValueError:
                continue
            role = line.get("type")
            if role not in ("user", "assistant") or line.get("isSidechain") or line.get("isMeta"):
                continue
            cwd = line.get("cwd") or cwd
            when = line.get("timestamp") or when
            if role == "assistant":
                provider = provider_of(line) or provider
            text = text_of((line.get("message") or {}).get("content"))
            if not text:
                continue
            if messages and messages[-1][0] == role:
                messages[-1] = (role, messages[-1][1] + "\n\n" + text)
            else:
                messages.append((role, text))
    return provider, cwd, messages, when


def candidates(event):
    session = event.get("session_id") or ""
    transcript = event.get("transcript_path") or ""
    cwd = event.get("cwd") or os.getcwd()
    # Sessions started without a folder live in per-session scratch dirs, so
    # "same folder" means "any other folderless session".
    if "/scratch-workspaces/" in cwd:
        files = glob.glob(os.path.join(PROJECTS, "*scratch-workspaces*", "*.jsonl"))
        window = WINDOW_NO_FOLDER
    else:
        folder = os.path.dirname(transcript) if transcript else os.path.join(
            PROJECTS, re.sub(r"[^A-Za-z0-9]", "-", cwd))
        files = glob.glob(os.path.join(folder, "*.jsonl"))
        window = WINDOW_FOLDER
    now = time.time()
    found = []
    for path in files:
        if os.path.basename(path) == session + ".jsonl":
            continue
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            continue
        if now - mtime <= window:
            found.append((mtime, path))
    return [p for _, p in sorted(found, reverse=True)]


def render(messages):
    names = {"user": "User", "assistant": "Assistant"}
    blocks, total = [], 0
    for role, text in reversed(messages[-MAX_MESSAGES:]):
        if len(text) > MAX_PER_MESSAGE:
            text = text[:MAX_PER_MESSAGE] + " […]"
        block = "%s: %s" % (names[role], text)
        if total + len(block) > MAX_TOTAL:
            break
        blocks.append(block)
        total += len(block)
    return "\n\n".join(reversed(blocks))


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        event = {}
    if event.get("source") not in (None, "startup", "clear"):
        return
    me = current_provider()
    for path in candidates(event):
        provider, cwd, messages, when = read_transcript(path)
        if not messages or provider is None:
            continue
        if provider == me:
            return
        label = {"claude": "Claude", "glm": "GLM"}
        context = (
            "MODE HANDOFF: the user's latest conversation ran in %s mode; you are now in %s mode. "
            "Both modes share memory, CLAUDE.md and files, but not chat history. Below is the end of "
            "that conversation (%s, folder %s). Treat it as context already agreed on and pick up "
            "where it stopped if the user asks. Don't repeat or summarize it unprompted.\n\n%s"
            % (label[provider], label[me], when or "unknown time", cwd or "?", render(messages))
        )
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                 "additionalContext": context}}, ensure_ascii=False))
        return


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
