# claude-desktop-glm

[![tests](https://github.com/SydersCuts/claude-desktop-glm/actions/workflows/tests.yml/badge.svg)](https://github.com/SydersCuts/claude-desktop-glm/actions/workflows/tests.yml)

Run Z.ai's GLM models inside the Claude desktop app on macOS, switch back to your Claude account with one click, and keep working on the same thing when you do.

The Claude app already has a third-party mode that can talk to any Anthropic-compatible gateway. This project sets it up for Z.ai and adds what the app is missing:

- GLM Setup, a small app that stores your Z.ai key in Keychain, checks that it works and writes the gateway settings, so you never touch the app's form.
- Claude-GLM Switch, which quits Claude, flips the mode and opens it again. Your Claude account stays signed in.
- A handoff between modes. Both modes share `~/.claude` (memory, `CLAUDE.md`, skills), but each keeps its own chat list. A `SessionStart` hook notices when the last conversation in a folder happened in the other mode and hands its tail to the new session, so you can pick up where you left off.
- ask_glm, an MCP tool for asking GLM something from a normal Claude chat without switching.

There is no proxy or background process, and the code uses only the Python standard library.

<p>
  <img src="docs/setup.png" width="420" alt="GLM Setup after a successful test">
  <img src="docs/switch.png" width="420" alt="Claude-GLM Switch asking to change modes">
</p>

## Requirements

- macOS and the Claude desktop app, in a version with third-party inference (Developer → Configure Third-Party Inference)
- A Z.ai API key with credit or a GLM Coding Plan
- Python 3.8 or newer. `/usr/bin/python3` works once Apple's command line tools are installed (`xcode-select --install`)

## Install

```bash
git clone https://github.com/SydersCuts/claude-desktop-glm.git
cd claude-desktop-glm
./install.sh
```

Options: `--lang en|pt-BR|es`, `--no-hook` to skip the handoff, `--no-mcp` to skip ask_glm.

The installer copies the code to `~/.local/share/claude-desktop-glm`, builds the two apps in `/Applications` (or `~/Applications` if that folder isn't writable), adds the hook to `~/.claude/settings.json` and registers the MCP server. Run it again to update.

## Use

1. Open GLM Setup, paste your key and pick a model for ask_glm.
2. Open Claude-GLM Switch whenever you want to change modes.
3. In GLM mode, work in the Code tab. The model picker shows "GLM (Z.ai)", "GLM (Z.ai) medium" and "GLM (Z.ai) fast".

To check the handoff, start a session in one mode, switch, open a new session in the same folder and ask what you were doing.

## Languages

The apps and messages are available in English, Brazilian Portuguese and Spanish, and follow your macOS language by default. To change it, use the "Language…" button in GLM Setup, pass `--lang` to the installer, or run:

```bash
python3 ~/.local/share/claude-desktop-glm/src/glmctl.py lang es
```

To add a language, copy `locales/en.json` to `locales/<code>.json`, translate the values and add the code to `LANGUAGES` in `src/common.py`. The tests check that every file has every key.

## How it works

The app stores its mode in `~/Library/Application Support/Claude-3p/claude_desktop_config.json` (`"deploymentMode": "1p"` or `"3p"`) and the gateway settings in `Claude-3p/configLibrary/`. GLM Setup writes an entry there that points at `https://api.z.ai/api/anthropic`.

The app refuses model IDs that look like another vendor's, including anything with `glm` in it. Z.ai's endpoint accepts Claude model IDs and answers with GLM, so the entry lists `claude-opus-5-5`, `claude-sonnet-5-5` and `claude-haiku-5-5` under GLM labels. Z.ai decides which GLM model answers.

For the same reason, the handoff hook can't tell the modes apart by model name. It reads the `entrypoint` field the app writes on each transcript line (`claude-desktop-3p` in third-party mode) and falls back to the format of the message ID.

### If the app stops accepting these model names

A future app version may only accept newer Claude IDs. Z.ai answers with GLM whatever Claude ID it receives, so swapping the names is enough. Add an `app_models` list to `~/.config/claude-desktop-glm/config.json`, using the IDs your app's model picker shows in Claude mode:

```json
{
  "model": "glm-5.1",
  "app_models": [
    {"name": "<new opus id>", "labelOverride": "GLM (Z.ai)", "anthropicFamilyTier": "opus", "isFamilyDefault": true},
    {"name": "<new sonnet id>", "labelOverride": "GLM (Z.ai) medium", "anthropicFamilyTier": "sonnet", "isFamilyDefault": true},
    {"name": "<new haiku id>", "labelOverride": "GLM (Z.ai) fast", "anthropicFamilyTier": "haiku", "isFamilyDefault": true}
  ]
}
```

Then write the entry again and switch modes:

```bash
python3 ~/.local/share/claude-desktop-glm/src/glmctl.py apply
```

## Limitations

- The files this project edits are undocumented. An app update can change them; if something stops working, check the issues.
- In third-party mode the Cowork tab runs with its own isolated config, so the hook and ask_glm don't reach it. Use the Code tab.
- The app keeps the gateway key in plain text in its own config file. That is how the app stores it.
- Transcripts from GLM mode show Claude model names, since those are the IDs sent to Z.ai.

## Uninstall

```bash
./uninstall.sh
```

This removes the apps, the hook and the MCP entries. Your key stays in Keychain until you delete it; the script prints the command. The GLM entry in the Claude app stays too, and you can remove it under Developer → Configure Third-Party Inference.

## Tests

```bash
python3 -m unittest discover tests
```

The tests use a temporary home folder and never touch your real settings or Keychain.

## License

MIT. Not affiliated with Anthropic or Z.ai.
