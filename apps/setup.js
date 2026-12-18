// GLM Setup: store the Z.ai key, pick the ask_glm model, test the key, then
// write the gateway into the Claude app's third-party settings.
// install.sh fills in ROOT and PYTHON before compiling with osacompile.
ObjC.import('Foundation');
const app = Application.currentApplication();
app.includeStandardAdditions = true;

const ROOT = '__ROOT__';
const PYTHON = '__PYTHON__';
const CTL = ROOT + '/src/glmctl.py';
const CONFIG_DIR = app.systemAttribute('HOME') + '/.config/claude-desktop-glm';
const SWITCH_APP = '__APPS__/Claude-GLM Switch.app';

const quote = s => "'" + String(s).replace(/'/g, "'\\''") + "'";
const sh = cmd => app.doShellScript(cmd);

// Run glmctl and return [ok, output]; stderr is folded into the output.
function ctl(args) {
  try { return [true, sh(quote(PYTHON) + ' ' + quote(CTL) + ' ' + args + ' 2>&1')]; }
  catch (e) { return [false, String(e.message || e)]; }
}

let S = {};
function loadStrings() {
  const [ok, out] = ctl('strings');
  S = ok ? JSON.parse(out) : {};
}
function t(key, values) {
  let s = S[key] || key;
  for (const k in values || {}) s = s.split('{' + k + '}').join(values[k]);
  return s;
}

function alert(text) {
  app.displayDialog(text, { buttons: [t('btn.ok')], defaultButton: t('btn.ok'), withTitle: t('setup.title'), withIcon: 'caution' });
}

function hasKey() {
  try { sh('/usr/bin/security find-generic-password -s claude-desktop-glm >/dev/null 2>&1'); return true; }
  catch (e) { return false; }
}

function chooseLanguage() {
  const names = { 'English': 'en', 'Português (Brasil)': 'pt-BR', 'Español': 'es' };
  const pick = app.chooseFromList(Object.keys(names), {
    withTitle: t('setup.title'), withPrompt: t('setup.pick_language'),
    okButtonName: t('btn.ok'), cancelButtonName: t('btn.cancel') });
  if (pick) { ctl('lang ' + names[pick[0]]); loadStrings(); }
}

// Returns the typed key ('' keeps the saved one) or null if cancelled.
function askKey(saved) {
  for (;;) {
    let r;
    try {
      r = app.displayDialog(t('setup.ask_key') + (saved ? '\n\n' + t('setup.keep_key') : ''), {
        defaultAnswer: '', hiddenAnswer: true, withTitle: t('setup.title'),
        buttons: [t('btn.language'), t('btn.cancel'), t('btn.continue')],
        defaultButton: t('btn.continue'), cancelButton: t('btn.cancel') });
    } catch (e) { return null; }
    if (r.buttonReturned === t('btn.language')) { chooseLanguage(); continue; }
    return r.textReturned.trim();
  }
}

function storeKey(key) {
  const tmp = sh('/bin/mkdir -p ' + quote(CONFIG_DIR) + ' && /usr/bin/mktemp ' + quote(CONFIG_DIR + '/.key-XXXXXX'));
  $(key).writeToFileAtomicallyEncodingError(tmp, false, $.NSUTF8StringEncoding, null);
  return ctl('save-key ' + quote(tmp));
}

function pickModel() {
  const [ok, out] = ctl('models');
  const models = ok ? out.split(/[\r\n]+/).filter(Boolean) : [];
  if (models.length) {
    const pick = app.chooseFromList(models, {
      withTitle: t('setup.title'), withPrompt: t('setup.pick_model'), defaultItems: [models[0]],
      okButtonName: t('btn.continue'), cancelButtonName: t('btn.cancel') });
    return pick ? pick[0] : null;
  }
  try {
    return app.displayDialog(t('setup.type_model'), {
      defaultAnswer: '', withTitle: t('setup.title'),
      buttons: [t('btn.cancel'), t('btn.continue')], defaultButton: t('btn.continue'), cancelButton: t('btn.cancel'),
    }).textReturned.trim();
  } catch (e) { return null; }
}

function run() {
  loadStrings();
  const saved = hasKey();
  const key = askKey(saved);
  if (key === null) return;
  if (!key && !saved) return alert(t('setup.no_key'));
  if (key) {
    const [ok, out] = storeKey(key);
    if (!ok) return alert(t('setup.key_failed', { error: out.slice(0, 400) }));
  }

  const model = pickModel();
  if (model === null) return;
  if (!model) return alert(t('setup.no_model'));
  ctl('set-model ' + quote(model));

  const [tested, answer] = ctl('test');
  if (!tested) return alert(t('setup.test_failed', { error: answer.slice(0, 700) }));
  const [applied, err] = ctl('apply');
  if (!applied) return alert(t('setup.apply_failed', { error: err.slice(0, 500) }));

  const labels = [t('label.default'), t('label.medium'), t('label.fast')].join(', ');
  let r;
  try {
    r = app.displayDialog(t('setup.done', { labels }), {
      buttons: [t('btn.later'), t('btn.switch_now')], defaultButton: t('btn.switch_now'),
      cancelButton: t('btn.later'), withTitle: t('setup.title') });
  } catch (e) { return; }
  if (r.buttonReturned === t('btn.switch_now')) sh('/usr/bin/open ' + quote(SWITCH_APP));
}
