/* The real Bengaluru box makers (makers.json, taken from snaplogo.in/lp/box-makers), matched by that page's
   rules: a maker is hidden only by what it states. An estimate, or something it never stated, keeps it in and
   is put to it as a question. Order: everything stated fits, then fewer gaps, then how likely the quantity is,
   then the page's match score. No paid rank. */

export const PAGE = 'https://snaplogo.in/lp/box-makers';
let makers = [], cityMean = 4.5;
export const count = () => makers.length;
export const maker = id => makers.find(m => m.id === id);
export async function loadMakers() {
  makers = (await (await fetch('makers.json')).json()).makers;
  const rated = makers.filter(m => m.rating && m.reviews);
  cityMean = rated.reduce((s, m) => s + m.rating * m.reviews, 0) / rated.reduce((s, m) => s + m.reviews, 0);
}

export const TYPE_WORDS = {
  mailer: ['mailer box', 'mailer boxes'], shipping: ['shipping carton', 'shipping cartons'], mono: ['mono carton', 'mono cartons'],
  rigid: ['rigid box', 'rigid boxes'], food: ['food box', 'food boxes'], tray_sleeve: ['tray or sleeve', 'trays or sleeves'],
  die_cut: ['die-cut box', 'die-cut boxes'],
};
/* which of their box types make this design */
export function typesFor({ family, code, material, fluted }) {
  if (material === 'rigid' || family.startsWith('rigid')) return ['rigid'];
  if (['0462', 'CAKE', 'MITHAI'].includes(code)) return ['food'];
  if (family === 'product') return ['mono'];
  if (family === 'sleeve') return ['tray_sleeve'];
  if (family === 'tray') return ['tray_sleeve', 'die_cut'];
  if (family === 'lidbase') return fluted ? ['die_cut', 'shipping'] : ['mono', 'die_cut'];
  return [family === 'shipping' ? 'shipping' : 'mailer'];
}

const PRINT = { offset: 'offset', flexo: 'flexo', digital: 'digital', screen: 'screen' };
const FINISH = { matte_lam: ['matte', 'matte lamination'], gloss_lam: ['gloss', 'gloss lamination'], varnish: ['varnish', 'varnish'],
  soft_touch: ['soft', 'soft-touch lamination'], uv_varnish: ['varnish', 'UV varnish'], uv_matte: ['uv', 'UV matte'], thermal: ['lam', 'thermal lamination'],
  pet_lam: ['lam', 'PET lamination'], drip_off: ['drip', 'drip-off'], food_grade: ['food', 'food-grade coating'],
  foil: ['foil', 'foil'], cold_foil: ['foil', 'foil'], spot_uv: ['uv', 'spot UV'], emboss: ['emboss', 'embossing'], deboss: ['emboss', 'debossing'], window: ['window', 'a window'] };

const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
function score(m, types) {
  const r = m.rank, seen = m.solicited ? Math.min(m.reviews || 0, 10) : m.reviews || 0;
  const rating = clamp((seen * (m.rating || cityMean) + 10 * cityMean) / (seen + 10) - 3.8, 0, 1) * 25 * (m.solicited ? 0.7 : 1);
  const proof = Math.min(20, 0.8 * (Math.min(r.photos, 3) / 3 * 8 + (r.machines ? 5 : 0) + (r.contact ? 5 : 0) + (r.clients ? 4 : 0) + (r.founded ? 3 : 0)
    + Math.min(r.chips.reduce((s, n) => s + (n >= 2 ? 2 : 1), 0), 6)));
  const figs = types.map(t => m.types[t]).filter(Boolean), stated = figs.some(f => f.stated);
  const est = figs.length ? (figs.some(f => f.conf === 'medium') ? 5 : 2) : 0;
  const complete = (stated ? 10 : r.smallOrders ? Math.max(4, est) : est)
    + (m.lead?.stated ? 6 : m.lead ? (m.lead.conf === 'medium' ? 3 : 1) : 0) + (r.payStated ? 5 : 0) + (m.printStated || r.plainOnly ? 4 : 0);
  const warns = Math.min(20, m.warns.reduce((s, w) => s + (w === 'Advance not honoured' ? 10 : 6), 0));
  return rating + proof + (r.quoted ? 15 : 0) + complete + 7.5 - warns;          // 7.5: no neighbourhood given, so no distance
}

/* need: days until it must be in hand (Infinity for no rush); travel: days from Bengaluru */
export function findMakers({ types, qty, print, finishes, ply, need, travel }, sure = new Map()) {      // sure: makers who quote it
  const fits = [], hidden = { type: 0, moq: [], late: 0 };
  for (const m of makers) {
    const listed = types.filter(t => t in m.types);
    if (!listed.length && !sure.has(m.id)) { hidden.type += 1; continue; }
    const figs = listed.map(t => m.types[t]).filter(Boolean);
    const moq = figs.find(f => f.stated) || [...figs].sort((a, b) => a.v - b.v)[0] || null;
    if (moq?.stated && moq.v > qty && !sure.has(m.id)) { hidden.moq.push(moq.v); continue; }
    const soonest = m.lead?.lo ?? m.lead?.hi;
    if (m.lead?.stated && soonest != null && soonest + 2 + travel > need && !sure.has(m.id)) { hidden.late += 1; continue; }
    const ask = [];                                                  // [what to ask them, whether it still looks fine]
    if (!moq) ask.push(['minimum order', m.rank.smallOrders]);
    else if (!moq.stated) ask.push(['minimum order', moq.v <= qty]);
    if (!m.lead?.stated || soonest == null) ask.push(['lead time', true]);
    const method = PRINT[print];
    if (method && !(m.printStated && m.print.includes(method))) ask.push([`${method} printing`, !m.printStated && m.print.includes(method)]);
    for (const [id, name] of new Map(finishes.map(f => FINISH[f]).filter(Boolean))) {
      if (!m.fin.includes(id) && !(m.fin.includes('lam') && /lamination/.test(name))) ask.push([name, false]);
    }
    if (ply && !(m.plyStated && m.ply.includes(ply))) ask.push([`${ply}-ply board`, !m.plyStated && m.ply.includes(ply)]);
    const tier = moq?.stated ? 0 : moq && moq.v <= qty ? (moq.conf === 'medium' ? 1 : 2) : m.rank.smallOrders ? 2
      : moq ? (moq.lo <= qty ? 3 : 4) : m.rank.largeRuns ? 4 : 3;
    fits.push({ m, moq, ask: ask.map(a => a[0]), gaps: ask.filter(a => !a[1]).length, confirmed: !ask.length, tier, score: score(m, listed) });
  }
  fits.sort((a, b) => b.confirmed - a.confirmed || a.gaps - b.gaps || a.tier - b.tier || b.score - a.score || a.m.id - b.m.id);
  return { fits, hidden };
}

/* which maker a brand went to, for the admin page. A random id for the browser, never a name, number or message.
   ?internal=1 marks this browser as ours (the studio's own switch), so testing stays out of the count. */
const store = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch { /* blocked */ } return null; };
const random = () => Math.random().toString(36).slice(2, 12) + Date.now().toString(36);
const mine = new URLSearchParams(location.search).get('internal');
if (mine === '1') store('snaplogo.internal', '1'); else if (mine === '0') store('snaplogo.internal', null);
let visitor = store('snaplogo.anon');
if (!visitor) { visitor = `a-${random()}`; store('snaplogo.anon', visitor); }

export function recordContact(how, id, about) {
  const maker = makers.find(m => m.id === id);
  if (!maker) return;
  const body = { anon_id: visitor, internal: mine === '1' || store('snaplogo.internal') === '1',
    events: [{ event_id: `find-${random()}`, name: 'maker_contact', ts: Date.now(), path: 'find',
      props: { maker: maker.name, maker_id: id, how, ...about } }] };
  navigator.sendBeacon?.('/api/events', new Blob([JSON.stringify(body)], { type: 'application/json' }));
}
