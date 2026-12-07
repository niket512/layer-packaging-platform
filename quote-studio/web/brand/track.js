// Funnel tracker for the brand studio (Phase 2; spec: docs/publishing/r4_instrumentation.md, server: backend/track.py).
// - Ids: an anonymous id in localStorage (adopting window.QS_LINK.visitor, the /b/<slug> cookie id, when present) and
//   a session id that rolls after 30 minutes without activity. Both go on every same-origin /api/ call as
//   X-Anon-Id / X-Session-Id (fetch is wrapped once here), with X-Internal: 1 for our own testing.
// - Internal: ?internal=1 (or ?qa=1, or QS_LINK.internal) marks this browser as ours, sticky; ?internal=0 clears it.
// - Batches: every 5 s or at 20 events with fetch keepalive; on page hide, navigator.sendBeacon in chunks under 60 KB.
// - Contact-free: no chat text, names or phone numbers ever go into events.
// Every storage access is wrapped: blocked storage (private mode, third-party iframe) falls back to memory.

const ENDPOINT = '/api/events';
const SESSION_IDLE_MS = 30 * 60 * 1000;
const FLUSH_MS = 5000, FLUSH_AT = 20, IDLE_MS = 60 * 1000, BEACON_MAX = 60000;
const K_ANON = 'snaplogo.anon', K_SESSION = 'snaplogo.studio.session', K_INTERNAL = 'snaplogo.internal';
const ATTR = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content', 'gclid'];

const mem = {};
const get = (store, k) => { try { return window[store].getItem(k); } catch { return mem[store + k] ?? null; } };
const put = (store, k, v) => {
  try { if (v == null) window[store].removeItem(k); else window[store].setItem(k, v); } catch { /* memory only */ }
  if (v == null) delete mem[store + k]; else mem[store + k] = v;
};
export const uuid = () => (crypto?.randomUUID ? crypto.randomUUID()
  : 'x' + Date.now().toString(36) + Math.random().toString(36).slice(2, 12) + Math.random().toString(36).slice(2, 12));
const ID_OK = v => typeof v === 'string' && /^[A-Za-z0-9_.:-]{6,64}$/.test(v);

const LINK = window.QS_LINK || null;
const qs = new URLSearchParams(location.search);

// ---------------------------------------------------------------- ids and flags
function anonId() {
  let a = get('localStorage', K_ANON);
  if (LINK && ID_OK(LINK.visitor) && a !== LINK.visitor) { a = LINK.visitor; put('localStorage', K_ANON, a); }
  if (!ID_OK(a)) { a = 'a-' + uuid().replace(/-/g, '').slice(0, 24); put('localStorage', K_ANON, a); }
  return a;
}

let session = null;                                 // {id, last, fresh}
function sessionId(touch = true) {
  const now = Date.now();
  if (!session) {
    try { session = JSON.parse(get('sessionStorage', K_SESSION) || 'null'); } catch { session = null; }
    if (session && !ID_OK(session.id)) session = null;
  }
  if (!session || now - (session.last || 0) > SESSION_IDLE_MS) session = { id: 's-' + uuid().replace(/-/g, '').slice(0, 24), last: now, fresh: true };
  if (touch) { session.last = now; put('sessionStorage', K_SESSION, JSON.stringify({ id: session.id, last: now })); }
  return session.id;
}

function internalFlag() {
  const q = qs.get('internal') ?? qs.get('qa');
  if (q === '1') put('localStorage', K_INTERNAL, '1');
  else if (q === '0') put('localStorage', K_INTERNAL, null);
  return q === '1' || !!LINK?.internal || get('localStorage', K_INTERNAL) === '1';
}

export const ids = { anon: anonId(), get session() { return sessionId(false); }, internal: internalFlag() };
const returning = !!get('localStorage', 'snaplogo.studio.seen');
put('localStorage', 'snaplogo.studio.seen', '1');

// ---------------------------------------------------------------- headers on every API call
const nativeFetch = window.fetch.bind(window);
const isApi = url => {
  try { const u = new URL(url, location.href); return u.origin === location.origin && u.pathname.startsWith('/api/'); } catch { return false; }
};
window.fetch = async (input, init = {}) => {
  const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input?.url;
  if (!isApi(url) || (typeof input !== 'string' && !(input instanceof URL))) return nativeFetch(input, init);
  const headers = new Headers(init.headers || {});
  headers.set('X-Anon-Id', ids.anon);
  headers.set('X-Session-Id', sessionId());
  if (ids.internal) headers.set('X-Internal', '1');
  const t0 = performance.now();
  const path = new URL(url, location.href).pathname;
  try {
    const r = await nativeFetch(input, { ...init, headers });
    if (!r.ok && !path.startsWith(ENDPOINT)) {
      let message = '';
      try { message = ((await r.clone().json())?.error || '').slice(0, 120); } catch { /* not JSON */ }
      track('error', { endpoint: endpointOf(path), method: (init.method || 'GET').toUpperCase(), status: r.status, message,
        ms: Math.round(performance.now() - t0) });
    }
    return r;
  } catch (e) {
    if (!path.startsWith(ENDPOINT)) track('error', { endpoint: endpointOf(path), method: (init.method || 'GET').toUpperCase(), status: 0,
      message: String(e?.message || e).slice(0, 120) });
    throw e;
  }
};
// "/api/briefs/BR-1A2B3C/ask" -> "/api/briefs/:id/ask": one row per endpoint in the funnel's error list
const endpointOf = p => p.replace(/\/(BR|Q|MK|AS|UP)-[A-Za-z0-9]+/g, '/:id').replace(/\/\d+(?=\/|$)/g, '/:n');

// ---------------------------------------------------------------- the queue
let queue = [], seq = 0, timer = 0, fails = 0, context = () => ({});
let maxStep = 0, stepAt = Date.now(), lastStep = null, activeMs = 0, activeFrom = Date.now(), idle = false, idleTimer = 0;

/** brand.js tells the tracker where the brand is: () => ({brief_id, step, path, step_index}) */
export function setContext(fn) { context = fn; }

export function track(name, props = {}, over = {}) {
  let c = {};
  try { c = context() || {}; } catch { /* page still booting */ }
  queue.push({ event_id: uuid(), name, ts: Date.now(), seq: ++seq,
    brief_id: over.brief_id ?? c.brief_id ?? null, step: over.step ?? c.step ?? null, path: over.path ?? c.path ?? null,
    props: clean(props) });
  if (queue.length >= FLUSH_AT) flush();
  else if (!timer) timer = setTimeout(flush, FLUSH_MS);
}

function clean(p) {
  const out = {};
  for (const [k, v] of Object.entries(p || {})) {
    if (v === undefined) continue;
    out[k] = typeof v === 'string' ? v.slice(0, 200) : v;
  }
  return out;
}

function body(events) {
  return JSON.stringify({ anon_id: ids.anon, session_id: sessionId(false), internal: ids.internal, events, ...(attrOnce ? { attribution: attrOnce } : {}) });
}
let attrOnce = null;                               // sent with the first batch only (the server keeps the first touch)

export async function flush() {
  clearTimeout(timer); timer = 0;
  if (!queue.length) return;
  const batch = queue.splice(0, 100);
  const payload = body(batch);
  try {
    const r = await nativeFetch(ENDPOINT, { method: 'POST', keepalive: payload.length < BEACON_MAX, headers: { 'Content-Type': 'application/json',
      'X-Anon-Id': ids.anon, 'X-Session-Id': sessionId(false), ...(ids.internal ? { 'X-Internal': '1' } : {}) }, body: payload });
    if (r.status >= 500) throw new Error('retry');
    attrOnce = null;
    fails = 0;
  } catch {
    if (queue.length < 500) queue.unshift(...batch);   // ids make the retry safe
    // a 502 while the host restarts (QA 24): wait and back off (10 s, 20 s ... 2 min), never retry straight away
    fails = Math.min(fails + 1, 4);
    clearTimeout(timer);
    timer = setTimeout(flush, FLUSH_MS * 2 ** fails);
    return;
  }
  if (queue.length) flush();
}

// on page hide: sendBeacon survives the unload; chunked under the 64 KiB beacon limit
function beaconFlush() {
  clearTimeout(timer); timer = 0;
  while (queue.length) {
    let n = Math.min(queue.length, 100);
    let payload = body(queue.slice(0, n));
    while (payload.length > BEACON_MAX && n > 1) { n = Math.ceil(n / 2); payload = body(queue.slice(0, n)); }
    let ok = false;
    try { ok = navigator.sendBeacon?.(ENDPOINT, new Blob([payload], { type: 'application/json' })); } catch { ok = false; }
    if (!ok) { flush(); return; }
    queue.splice(0, n);
    attrOnce = null;
  }
}

// ---------------------------------------------------------------- steps, idle, page hidden, errors
/** a step came into view: step_view, and the clock for ms_on_step */
export function stepView(step, index, via) {
  if (step === lastStep) return;
  lastStep = step; stepAt = Date.now();
  maxStep = Math.max(maxStep, index || 0);
  track('step_view', { index, via }, { step });
}
export const msOnStep = () => Date.now() - stepAt;

function wake() {
  if (idle) { idle = false; activeFrom = Date.now(); track('active', {}); }
  clearTimeout(idleTimer);
  idleTimer = setTimeout(() => {
    idle = true; activeMs += Date.now() - activeFrom;
    track('idle', { ms_on_step: msOnStep() });
  }, IDLE_MS);
}
['pointerdown', 'keydown', 'scroll', 'touchstart', 'wheel'].forEach(t => addEventListener(t, wake, { passive: true, capture: true }));
wake();

let hiddenSent = false;
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'hidden') {
    if (!idle) activeMs += Date.now() - activeFrom;
    activeFrom = Date.now();
    track('page_hidden', { last_step: lastStep, max_step_index: maxStep, ms_on_step: msOnStep(), active_ms: activeMs });
    hiddenSent = true;
    beaconFlush();
  } else {
    activeFrom = Date.now();
    sessionId();                                    // a return after 30 min starts a new session
  }
});
addEventListener('pagehide', () => {
  if (!hiddenSent) track('page_hidden', { last_step: lastStep, max_step_index: maxStep, ms_on_step: msOnStep(), active_ms: activeMs, via: 'pagehide' });
  beaconFlush();
});
addEventListener('error', e => track('error', { kind: 'js', message: String(e.message || '').slice(0, 120),
  where: `${(e.filename || '').split('/').pop()}:${e.lineno || 0}` }));
addEventListener('unhandledrejection', e => {
  const m = String(e.reason?.message || e.reason || '');
  if (e.reason?.status) return;                     // an API error: already logged by the fetch wrapper
  track('error', { kind: 'promise', message: m.slice(0, 120) });
});

// ---------------------------------------------------------------- session_start (once per session)
export function sessionStart(extra = {}) {
  sessionId();
  const a = {};
  for (const k of ATTR) if (qs.get(k)) a[k] = qs.get(k).slice(0, 300);
  const ref = qs.get('referrer') || qs.get('ref') || document.referrer;
  if (ref) a.referrer = ref.slice(0, 300);
  a.landing_path = (qs.get('landing') || qs.get('landing_path') || location.pathname + location.search).slice(0, 300);
  a.via = (qs.get('via') || LINK?.via || '').slice(0, 60) || undefined;
  attrOnce = Object.fromEntries(Object.entries(a).filter(([, v]) => v));
  if (!session?.fresh && !extra.force) return;     // a reload inside the session: no second start
  session.fresh = false;
  let framed = false;
  try { framed = window.top !== window.self; } catch { framed = true; }
  track('session_start', { ...attrOnce, maker: qs.get('maker') || LINK?.maker, link: LINK?.slug, brief: qs.get('brief') || undefined,
    d: qs.get('d') || undefined, returning, framed, viewport: `${innerWidth}x${innerHeight}`, ...extra });
}

// tell the page that framed us (snaplogo.in/lp/studio/<factory>), for a later Ads conversion; never anything personal
export function tellParent(name) {
  try { if (window.parent !== window) window.parent.postMessage({ type: 'qs:event', name }, '*'); } catch { /* cross-origin quirks */ }
}

window.__track = { ids, track, flush, get queue() { return queue; } };   // handy when checking in the console
