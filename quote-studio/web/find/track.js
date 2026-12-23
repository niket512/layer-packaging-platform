/* What happens on /find/, for /admin/marketplace/: visits, taps, suppliers listed, WhatsApp taps (backend/find_report.py).
   A random id for the browser, never a name, number or anything typed.
   ?internal=1 marks this browser as ours (the studio's own switch), so testing stays out of the count. */
const store = (where, k, v) => {
  try { const s = window[where]; if (v === undefined) return s.getItem(k); if (v === null) s.removeItem(k); else s.setItem(k, v); } catch { /* blocked */ }
  return null;
};
const random = () => Math.random().toString(36).slice(2, 12) + Date.now().toString(36);
const mine = new URLSearchParams(location.search).get('internal');
if (mine === '1') store('localStorage', 'snaplogo.internal', '1'); else if (mine === '0') store('localStorage', 'snaplogo.internal', null);
const internal = mine === '1' || store('localStorage', 'snaplogo.internal') === '1';
let visitor = store('localStorage', 'snaplogo.anon');
if (!visitor) { visitor = `a-${random()}`; store('localStorage', 'snaplogo.anon', visitor); }

/* a visit: one tab, until half an hour passes with nothing done */
const IDLE = 30 * 60 * 1000;
let visit = null;
try { visit = JSON.parse(store('sessionStorage', 'find.visit')); } catch { /* none yet */ }
function session() {
  const now = Date.now(), fresh = !visit || now - visit.last > IDLE;
  visit = { id: fresh ? `f-${random()}` : visit.id, last: now };
  store('sessionStorage', 'find.visit', JSON.stringify(visit));
  return { id: visit.id, fresh };
}

let queue = [], timer = 0;
const page = document.documentElement.dataset.page;          // unset on /find/ itself
function flush() {
  clearTimeout(timer); timer = 0;
  while (queue.length) {
    const sid = queue[0].sid, batch = queue.filter(e => e.sid === sid).slice(0, 50);
    queue = queue.filter(e => !batch.includes(e));
    const body = JSON.stringify({ anon_id: visitor, session_id: sid, internal, events: batch.map(({ sid: _, ...e }) => e) });
    try { navigator.sendBeacon?.('/api/events', new Blob([body], { type: 'application/json' })); } catch { /* counting never breaks the page */ }
  }
}
function add(sid, name, props) {
  queue.push({ sid, event_id: `find-${random()}`, name, ts: Date.now(), path: 'find', props: page ? { ...props, page } : props });
  timer ||= setTimeout(flush, 1500);
}
/* where they came from: the site that sent them and its campaign tags, never a full address */
function arrived() {
  const q = new URLSearchParams(location.search);
  let from = '';
  try { from = document.referrer ? new URL(document.referrer).hostname : ''; } catch { /* not a web address */ }
  return Object.fromEntries(Object.entries({ from, source: q.get('utm_source'), campaign: q.get('utm_campaign') }).filter(([, v]) => v));
}
export function track(name, props = {}) {
  const s = session();
  if (s.fresh && name !== 'find_visit') add(s.id, 'find_visit', arrived());   // back after a break
  add(s.id, name, props);
}
export function trackVisit() { add(session().id, 'find_visit', arrived()); }
export const sendNow = flush;                                                  // before they leave for WhatsApp
addEventListener('pagehide', flush);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') flush(); });
