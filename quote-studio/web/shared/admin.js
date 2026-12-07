// Admin key for the factory workspace and the console (the brand studio never loads this file).
// The server asks for ADMIN_KEY on maker and console routes. This wraps fetch: every same-origin /api/ call
// carries the key from localStorage; a 401 asks for it once and retries. ?key=... in the URL is saved and removed.
const KEY = 'snaplogo.adminKey';
const get = () => { try { return localStorage.getItem(KEY) || ''; } catch { return ''; } };
const set = v => { try { v ? localStorage.setItem(KEY, v) : localStorage.removeItem(KEY); } catch { /* private mode */ } };

try {
  const u = new URL(location.href);
  if (u.searchParams.get('key')) {
    set(u.searchParams.get('key').trim());
    u.searchParams.delete('key');
    history.replaceState(history.state, '', u.pathname + u.search + u.hash);
  }
} catch { /* ignore */ }

const orig = window.fetch.bind(window);
// a factory's own workspace (/f/<name>, window.QS_MAKER from the server): signed in by its password cookie, so no
// admin key and never a prompt; a 401 means the session ended, and a reload shows the sign-in page
const MAKER = window.QS_MAKER || null;
let asking = null;                       // one prompt for many parallel 401s

function ask(wrong) {
  if (!asking) {
    asking = Promise.resolve().then(() => {
      const k = (prompt(wrong ? 'That admin key did not work. Admin key:' : 'Admin key for the Snaplogo workspace:') || '').trim();
      if (k) set(k);
      return k;
    }).finally(() => { setTimeout(() => { asking = null; }, 0); });
  }
  return asking;
}

window.fetch = async (input, init = {}) => {
  const url = typeof input === 'string' ? input : input.url;
  const path = url.startsWith(location.origin) ? url.slice(location.origin.length) : url;
  if (!path.startsWith('/api/')) return orig(input, init);
  const send = k => {
    const h = new Headers(init.headers || (typeof input !== 'string' ? input.headers : undefined) || {});
    if (!MAKER && k) h.set('X-Admin-Key', k);
    return orig(input, { ...init, headers: h });
  };
  let r = await send(get());
  if (MAKER && r.status === 401) { location.reload(); return r; }
  for (let i = 0; !MAKER && r.status === 401 && i < 2; i++) {
    const k = await ask(i > 0 || !!get());
    if (!k) break;
    r = await send(k);
  }
  return r;
};

export const adminKey = { get, set, clear: () => set('') };
