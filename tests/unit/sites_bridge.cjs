const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const code = fs.readFileSync('app/interfaces/web/static/sites-bridge.js', 'utf8');
const SITE = 'https://idea-agency-hub.flowerylemon16.chatgpt.site';
const TYPE = 'idea-os-bridge-v1';
const SESSION = '00000000-0000-4000-8000-000000000001';
let seq = 10;
function setup() {
  const sent = [], calls = [], listeners = {}, elements = {};
  const opener = { postMessage: (message, origin) => sent.push({ message, origin }) };
  const window = { opener, location: { origin: 'https://source.test' },
    addEventListener: (name, fn) => { listeners[name] = fn; }, close() {} };
  let response = { status: 200, ok: true, json: async () => [{ id: 'one' }], blob: async () => new Blob(['file']) };
  const fetch = async (url, options) => { calls.push({ url, options }); return response; };
  const document = { getElementById(id) {
    return elements[id] ||= { hidden: true, textContent: '',
      addEventListener(name, fn) { this[name] = fn; } };
  } };
  vm.runInNewContext(code, { window, document, fetch, URL, TextEncoder, Map, Set, Blob, FormData });
  const message = (data, overrides = {}) => listeners.message({ origin: SITE,
    source: opener, data: { type: TYPE, session: SESSION, ...data }, ...overrides });
  return { sent, calls, message, elements, setResponse: (r) => { response = r; } };
}
const id = () => '00000000-0000-4000-8000-' + String(seq++).padStart(12, '0');
(async () => {
  const h = setup();
  await new Promise(resolve => setImmediate(resolve));
  await h.message({ action: 'hello' }, { origin: 'https://attacker.test' });
  await h.message({ action: 'hello' }, { source: {} });
  assert.equal(h.sent.length, 0);
  await h.message({ action: 'hello' });
  assert.equal(h.sent[0].message.action, 'ready');
  assert.equal(h.sent[0].origin, SITE);
  const readsBefore = h.calls.length;
  for (const [method, path] of [['DELETE', '/clients/a'], ['POST', '/auth/google/logout'],
    ['POST', '/chat/commands'], ['POST', '/internal/reminders/run'],
    ['GET', '//attacker.test/clients'], ['GET', '/clients/../auth/google/me'],
    ['GET', '/clients?redirect=https://attacker.test'], ['GET', '/clients%2f..%2fauth'],
    ['GET', '/clients#fragment'], ['POST', '/files/one/share']]) {
    await h.message({ id: id(), method, path });
    assert.equal(h.sent.at(-1).message.status, 403, path);
  }
  assert.equal(h.calls.length, readsBefore);
  await h.message({ id: id(), method: 'GET', path: '/clients' });
  assert.equal(h.calls.at(-1).url, '/api/v1/clients');
  assert.equal(h.calls.at(-1).options.credentials, 'same-origin');
  assert.equal(h.calls.at(-1).options.redirect, 'error');
  assert.equal(h.sent.at(-1).message.ok, true);
  await h.message({ id: id(), method: 'GET', path: '/calendar/events?time_min=2026-12-01T00%3A00%3A00Z&time_max=2027-12-01T00%3A00%3A00Z' });
  assert.equal(h.sent.at(-1).message.ok, true, 'encoded query dates must be accepted');
  await h.message({ id: id(), method: 'UPLOAD', path: '/clients/00000000-0000-4000-8000-000000000000/attachments', body: { file: new Blob(['hello']) } });
  assert.equal(h.calls.at(-1).options.method, 'POST');
  assert.equal(h.calls.at(-1).options.body instanceof FormData, true);
  assert.equal(h.sent.at(-1).message.ok, true);
  await h.message({ id: id(), method: 'UPLOAD', path: '/clients/00000000-0000-4000-8000-000000000000/attachments', body: { file: 'not a file' } });
  assert.equal(h.sent.at(-1).message.status, 413);
  const mutationId = id();
  await h.message({ id: mutationId, method: 'POST', path: '/clients', body: { name: 'new' } });
  const count = h.calls.length;
  await h.message({ id: mutationId, method: 'POST', path: '/clients', body: { name: 'new' } });
  assert.equal(h.calls.length, count, 'duplicate writes must not reexecute');
  await h.message({ id: id(), method: 'POST', path: '/clients', body: { name: 'x'.repeat(2100000) } });
  assert.equal(h.sent.at(-1).message.status, 413);
  assert.equal(h.calls.length, count);
  await h.message({ id: id(), method: 'GET', path: '/clients', session: id() });
  assert.equal(h.calls.length, count, 'wrong session must not execute');
  h.elements.disconnect.click();
  await h.message({ id: id(), method: 'GET', path: '/clients' });
  assert.equal(h.calls.length, count, 'disconnected channel must not execute');
  console.log('Sites bridge: origin/source/session isolation, allowlist, credentials, replay and size checks passed');
})().catch(error => { console.error(error); process.exit(1); });
