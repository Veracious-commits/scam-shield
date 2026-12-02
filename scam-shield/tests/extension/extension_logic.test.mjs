// Tests the extension's real source files against a live Scam Shield server, with a mock of the chrome.* APIs.
// Start the server first (python start.py), then:   cd tests/extension && npm install && npm test
// Set SCAMSHIELD_URL if the server is not on http://localhost:8000.
// Limits: this does not load the extension in Chrome, so manifest/permission/service-worker lifecycle
// behaviour is NOT covered. Load it via chrome://extensions as well.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';
import { JSDOM } from 'jsdom';

const EXT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../extension');
const BASE = process.env.SCAMSHIELD_URL || 'http://localhost:8000';
const read = (f) => fs.readFileSync(path.join(EXT, f), 'utf8');
const DEAD = 'http://127.0.0.1:9'; // nothing listens here
const SCAM = 'Dear customer, your SBI account will be blocked today. Update KYC at sbi-kyc-update.xyz/login and share OTP';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

let serverUp = false;
for (let i = 0; i < 20 && !serverUp; i += 1) {
  try { await fetch(`${BASE}/health`); serverUp = true; } catch { await sleep(500); }
}
const live = { skip: serverUp ? false : `server not reachable at ${BASE}` };

function makeChrome({ sync = {}, session = {}, hasPerm = false, grant = true } = {}) {
  const calls = { menus: [], badge: [], opened: 0, perms: [] };
  const listeners = {};
  const area = (obj) => ({
    async get(keys) {
      if (typeof keys === 'string') return { [keys]: obj[keys] };
      const out = { ...keys };
      for (const k of Object.keys(keys)) if (k in obj) out[k] = obj[k];
      return out;
    },
    async set(v) { Object.assign(obj, v); },
  });
  const chrome = {
    storage: { sync: area(sync), session: area(session) },
    contextMenus: { create: (o) => calls.menus.push(o), onClicked: { addListener: (f) => { listeners.clicked = f; } } },
    runtime: { onInstalled: { addListener: (f) => { listeners.installed = f; } } },
    action: {
      setBadgeText: async (o) => calls.badge.push(['text', o.text]),
      setBadgeBackgroundColor: async (o) => calls.badge.push(['color', o.color]),
      openPopup: async () => { calls.opened += 1; },
    },
    permissions: {
      contains: async () => hasPerm,
      request: async (o) => { calls.perms.push(o); return grant; },
    },
  };
  return { chrome, calls, listeners, stores: { sync, session } };
}

/** Like a <script> tag: top-level const/function are shared between scripts in the same page. */
function runScript(dom, file) {
  new vm.Script(read(file), { filename: file }).runInContext(dom.getInternalVMContext());
}

function loadWorker(env) {
  const ctx = vm.createContext({ chrome: env.chrome, fetch, URL, console, setTimeout });
  ctx.importScripts = (f) => vm.runInContext(read(f), ctx);
  vm.runInContext(read('background.js'), ctx);
  return ctx;
}

async function openPopup(env, fetchImpl = fetch) {
  const dom = new JSDOM(read('popup.html').replace(/<script[^>]*><\/script>/g, ''), {
    runScripts: 'outside-only', url: 'chrome-extension://test/popup.html',
  });
  const w = dom.window;
  w.chrome = env.chrome; w.fetch = fetchImpl;
  runScript(dom, 'api.js');
  runScript(dom, 'popup.js');
  await sleep(150);
  return w;
}

test('manifest is valid MV3 and references files that exist', () => {
  const m = JSON.parse(read('manifest.json'));
  assert.equal(m.manifest_version, 3);
  for (const f of [m.background.service_worker, m.action.default_popup, m.options_ui.page, ...Object.values(m.icons)]) {
    assert.ok(fs.existsSync(path.join(EXT, f)), `${f} is missing`);
  }
  for (const p of ['contextMenus', 'storage']) assert.ok(m.permissions.includes(p));
});

test('checkText returns a scam verdict from the live server', live, async () => {
  const env = makeChrome({ sync: { apiBase: BASE } });
  const ctx = vm.createContext({ chrome: env.chrome, fetch, console });
  vm.runInContext(read('api.js'), ctx);
  const r = await ctx.checkText(SCAM);
  assert.equal(r.verdict, 'scam');
  assert.ok(r.reasons.length > 0);
});

test('checkText gives readable errors for unreachable server, 429 and 500', async () => {
  const env = makeChrome({ sync: { apiBase: DEAD } });
  const ctx = vm.createContext({ chrome: env.chrome, fetch, console });
  vm.runInContext(read('api.js'), ctx);
  await assert.rejects(ctx.checkText('hi'), /Can't reach http:\/\/127\.0\.0\.1:9/);
  for (const [status, re] of [[429, /Too many checks/], [500, /error \(500\)/]]) {
    ctx.fetch = async () => ({ ok: false, status });
    await assert.rejects(ctx.checkText('hi'), re);
  }
});

test('default server address is localhost:8000', async () => {
  const env = makeChrome();
  const ctx = vm.createContext({ chrome: env.chrome, fetch, console });
  vm.runInContext(read('api.js'), ctx);
  assert.equal(await ctx.getApiBase(), 'http://localhost:8000');
});

test('service worker registers the right-click menu for selections', () => {
  const env = makeChrome();
  loadWorker(env);
  env.listeners.installed();
  assert.equal(env.calls.menus.length, 1);
  assert.equal(JSON.stringify(env.calls.menus[0].contexts), '["selection"]');
});

test('right-click check: badge, stored result and popup opening', live, async () => {
  const env = makeChrome({ sync: { apiBase: BASE } });
  loadWorker(env);
  await env.listeners.clicked({ menuItemId: 'scamshield-check-selection', selectionText: `  ${SCAM}  ` });
  assert.equal(JSON.stringify(env.calls.badge.slice(-2)), JSON.stringify([['color', '#b42318'], ['text', '!']]));
  assert.equal(env.stores.session.last.result.verdict, 'scam');
  assert.equal(env.stores.session.last.text, SCAM);
  assert.equal(env.calls.opened, 1);
});

test('right-click check with server down stores an error, not a crash', async () => {
  const env = makeChrome({ sync: { apiBase: DEAD } });
  loadWorker(env);
  await env.listeners.clicked({ menuItemId: 'scamshield-check-selection', selectionText: SCAM });
  assert.match(env.stores.session.last.error, /Can't reach/);
  assert.equal(env.calls.badge.at(-1)[1], '…');
});

test('right-click on other menu ids or empty selection does nothing', async () => {
  const env = makeChrome();
  loadWorker(env);
  await env.listeners.clicked({ menuItemId: 'other', selectionText: SCAM });
  await env.listeners.clicked({ menuItemId: 'scamshield-check-selection', selectionText: '' });
  assert.equal(env.calls.badge.length, 0);
});

test('popup shows a fresh right-click result and clears the badge', async () => {
  const result = { verdict: 'scam', scam_probability: 0.97, reasons: ['Asks for your UPI PIN'] };
  const env = makeChrome({ session: { last: { text: SCAM, result, at: Date.now() } } });
  const w = await openPopup(env);
  assert.equal(w.document.getElementById('msg').value, SCAM);
  assert.equal(w.document.getElementById('title').textContent, 'Very likely a scam');
  assert.equal(w.document.getElementById('pct').textContent, '97% estimated scam likelihood');
  assert.equal(w.document.querySelectorAll('#reasons li').length, 1);
  assert.equal(JSON.stringify(env.calls.badge.at(-1)), JSON.stringify(['text', '']));
});

test('popup ignores a stale right-click result', async () => {
  const stale = { text: 'old', result: { verdict: 'scam', scam_probability: 1, reasons: [] }, at: Date.now() - 10 * 60 * 1000 };
  const w = await openPopup(makeChrome({ session: { last: stale } }));
  assert.equal(w.document.getElementById('msg').value, '');
  assert.equal(w.document.getElementById('result').hidden, true);
});

test('popup: manual check against the live server', live, async () => {
  const w = await openPopup(makeChrome({ sync: { apiBase: BASE } }));
  w.document.getElementById('msg').value = SCAM;
  w.document.getElementById('check').click();
  await sleep(800);
  assert.equal(w.document.getElementById('title').textContent, 'Very likely a scam');
  assert.ok(w.document.querySelectorAll('#reasons li').length > 0);
});

test('popup: empty input and unreachable server show errors', async () => {
  const w = await openPopup(makeChrome({ sync: { apiBase: DEAD } }));
  w.document.getElementById('check').click();
  await sleep(50);
  assert.equal(w.document.getElementById('error').textContent, 'Paste a message first.');
  w.document.getElementById('msg').value = 'hello';
  w.document.getElementById('check').click();
  await sleep(300);
  assert.match(w.document.getElementById('error').textContent, /Can't reach/);
  assert.equal(w.document.getElementById('result').hidden, true);
});

test('popup never interprets message text as HTML', async () => {
  const result = { verdict: 'suspicious', scam_probability: 0.6, reasons: ['<img src=x onerror=window.__x=1>'] };
  const env = makeChrome({ session: { last: { text: 'x', result, at: Date.now() } } });
  const w = await openPopup(env);
  assert.equal(w.document.querySelectorAll('#reasons img').length, 0);
  assert.ok(w.document.querySelector('#reasons li').textContent.includes('<img'));
});

async function runOptions(env, value) {
  const dom = new JSDOM(read('options.html').replace(/<script[^>]*><\/script>/g, ''), { runScripts: 'outside-only' });
  const w = dom.window;
  w.chrome = env.chrome;
  runScript(dom, 'api.js');
  runScript(dom, 'options.js');
  await sleep(100);
  w.document.getElementById('base').value = value;
  w.document.getElementById('save').click();
  await sleep(150);
  return w.document.getElementById('msg').textContent;
}

test('options: rejects invalid addresses', async () => {
  const env = makeChrome();
  assert.match(await runOptions(env, 'not a url'), /Enter a full address/);
  assert.match(await runOptions(env, 'ftp://example.com'), /Enter a full address/);
  assert.equal(env.stores.sync.apiBase, undefined);
});

test('options: asks for permission, saves only the origin, respects a denial', async () => {
  const granted = makeChrome({ grant: true });
  assert.equal(await runOptions(granted, 'https://scam.example.com/some/path'), 'Saved.');
  assert.equal(granted.stores.sync.apiBase, 'https://scam.example.com');
  assert.equal(JSON.stringify(granted.calls.perms[0]), JSON.stringify({ origins: ['https://scam.example.com/*'] }));

  const denied = makeChrome({ grant: false });
  assert.match(await runOptions(denied, 'https://scam.example.com'), /not saved/);
  assert.equal(denied.stores.sync.apiBase, undefined);

  const already = makeChrome({ hasPerm: true });
  await runOptions(already, 'http://localhost:9000');
  assert.equal(already.calls.perms.length, 0); // no prompt when permission is already held
});
