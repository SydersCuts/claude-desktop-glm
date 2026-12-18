"""stdio MCP server with one tool, ask_glm. Standard library only."""
import json
import sys

from common import UserError
import zai

VERSION = "1.0.0"

TOOLS = [{
    "name": "ask_glm",
    "description": (
        "Send a question or task to GLM (Z.ai) and return its answer. GLM cannot see this "
        "conversation: put everything it needs in `question`, `context` or `files`. Use it when "
        "the user wants GLM to do, review or weigh in on something. For long material pass "
        "absolute paths in `files`; the server reads them, so the text doesn't go through the chat."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "question": {"type": "string", "description": "The full request for GLM, self-contained."},
            "context": {"type": "string", "description": "Supporting text: excerpts, data, a summary of the chat so far."},
            "files": {"type": "array", "items": {"type": "string"},
                      "description": "Absolute paths of text files for GLM to read (up to 400 KB each)."},
            "system": {"type": "string", "description": "Optional system prompt (role, tone, format)."},
            "model": {"type": "string", "description": "GLM model ID, to override the configured one."},
            "max_tokens": {"type": "integer", "description": "Maximum answer length. Default 8192."},
        },
        "required": ["question"],
    },
}]


def reply(msg_id, result=None, error=None):
    out = {"jsonrpc": "2.0", "id": msg_id}
    if error is not None:
        out["error"] = error
    else:
        out["result"] = result
    sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def call_tool(args):
    try:
        text = zai.ask(
            str(args.get("question") or ""),
            context=str(args.get("context") or ""),
            files=args.get("files") or (),
            system=str(args.get("system") or ""),
            model=str(args.get("model") or ""),
            max_tokens=args.get("max_tokens") or 8192,
        )
        return {"content": [{"type": "text", "text": text}]}
    except (UserError, ValueError, TypeError) as e:
        return {"content": [{"type": "text", "text": str(e)}], "isError": True}


def handle(msg):
    method, msg_id = msg.get("method"), msg.get("id")
    if msg_id is None:
        return
    if method == "initialize":
        version = (msg.get("params") or {}).get("protocolVersion") or "2024-11-05"
        reply(msg_id, {"protocolVersion": version, "capabilities": {"tools": {}},
                       "serverInfo": {"name": "glm", "version": VERSION}})
    elif method == "ping":
        reply(msg_id, {})
    elif method == "tools/list":
        reply(msg_id, {"tools": TOOLS})
    elif method == "tools/call":
        params = msg.get("params") or {}
        if params.get("name") != "ask_glm":
            reply(msg_id, error={"code": -32602, "message": "Unknown tool: %s" % params.get("name")})
        else:
            reply(msg_id, call_tool(params.get("arguments") or {}))
    elif method in ("resources/list", "prompts/list"):
        reply(msg_id, {method.split("/")[0]: []})
    else:
        reply(msg_id, error={"code": -32601, "message": "Method not found: %s" % method})


def main():
    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        for m in msg if isinstance(msg, list) else [msg]:
            if isinstance(m, dict):
                handle(m)


if __name__ == "__main__":
    main()
