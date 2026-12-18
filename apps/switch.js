// Claude-GLM Switch: flip the Claude desktop app between your Anthropic account
// ("1p") and the third-party gateway set up by GLM Setup ("3p").
//
// The app keeps the mode in Claude-3p/claude_desktop_config.json under
// "deploymentMode". Each mode has its own data folder, so switching does not
// sign you out of your Claude account.
ObjC.import('Foundation');
ObjC.import('AppKit');
const app = Application.currentApplication();
app.includeStandardAdditions = true;

const ROOT = '__ROOT__';
const PYTHON = '__PYTHON__';
const BUNDLE = 'com.anthropic.claudefordesktop';
const fm = $.NSFileManager.defaultManager;

// CDG_SWITCH_FILE points the switch at a scratch file and skips the UI (tests only).
const testFile = $.NSProcessInfo.processInfo.environment.objectForKey('CDG_SWITCH_FILE').js;
const DIR = testFile ? testFile.replace(/\/[^/]+$/, '') : app.systemAttribute('HOME') + '/Library/Application Support/Claude-3p';
const FILE = testFile || DIR + '/claude_desktop_config.json';

const quote = s => "'" + String(s).replace(/'/g, "'\\''") + "'";
let S = {};
try { S = JSON.parse(app.doShellScript(quote(PYTHON) + ' ' + quote(ROOT + '/src/glmctl.py') + ' strings')); } catch (e) {}
function t(key, values) {
  let s = S[key] || key;
  for (const k in values || {}) s = s.split('{' + k + '}').join(values[k]);
  return s;
}

function dialog(text, opts) {
  return app.displayDialog(text, Object.assign({ withTitle: t('switch.title') }, opts));
}
function alert(text) {
  dialog(text, { buttons: [t('btn.ok')], defaultButton: t('btn.ok'), withIcon: 'caution' });
}

function readConfig() {
  const s = $.NSString.stringWithContentsOfFileEncodingError(FILE, $.NSUTF8StringEncoding, null);
  if (s.isNil()) return {};
  let data;
  try { data = JSON.parse(s.js); } catch (e) {}
  if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error(t('switch.bad_file', { file: FILE }));
  return data;
}

function writeConfig(cfg) {
  fm.createDirectoryAtPathWithIntermediateDirectoriesAttributesError(DIR, true, $(), null);
  const ok = $(JSON.stringify(cfg, null, 2) + '\n').writeToFileAtomicallyEncodingError(FILE, true, $.NSUTF8StringEncoding, null);
  if (!ok) throw new Error(t('switch.write_failed', { file: FILE }));
}

function gatewayConfigured() {
  const items = fm.contentsOfDirectoryAtPathError(DIR + '/configLibrary', null);
  if (items.isNil()) return false;
  return items.js.map(x => x.js).some(n => n.endsWith('.json') && n !== '_meta.json');
}

const running = () => $.NSRunningApplication.runningApplicationsWithBundleIdentifier(BUNDLE).js;

function quitClaude() {
  running().forEach(a => a.terminate);
  for (let i = 0; i < 60 && running().length; i++) delay(0.5);
  return running().length === 0;
}

function run() {
  let current;
  try { current = readConfig().deploymentMode === '3p' ? '3p' : '1p'; }
  catch (e) { if (testFile) throw e; return alert(e.message); }
  const next = current === '3p' ? '1p' : '3p';

  if (!testFile) {
    if (next === '3p' && !gatewayConfigured()) return alert(t('switch.not_configured'));
    const name = m => t(m === '3p' ? 'switch.mode_3p' : 'switch.mode_1p');
    let text = t('switch.confirm', { current: name(current), next: name(next) });
    if (running().length) text += '\n\n' + t('switch.will_restart');
    try {
      dialog(text, { buttons: [t('btn.cancel'), t('btn.switch')], defaultButton: t('btn.switch'), cancelButton: t('btn.cancel') });
    } catch (e) { return; }
    if (running().length && !quitClaude()) return alert(t('switch.not_closed'));
  }

  // Read again after quitting: the app may have saved preferences on the way out.
  const cfg = readConfig();
  cfg.deploymentMode = next;
  writeConfig(cfg);

  if (testFile) return current + ' -> ' + next;
  delay(1);
  app.doShellScript('/usr/bin/open -b ' + BUNDLE);
}
