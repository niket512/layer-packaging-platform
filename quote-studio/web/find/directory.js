/* The real Bengaluru box makers (makers.json, taken from snaplogo.in/lp/box-makers). A maker is listed for what
   the box is made of, and for nothing else: quantity, print, finish and dates are for the maker to answer.
   The order here is chance, never paid; the page puts those with an instant quote above it. */

export const PAGE = 'https://snaplogo.in/lp/box-makers';
let makers = [];
export const count = () => makers.length;
export const maker = id => makers.find(m => m.id === id);
export async function loadMakers() {
  makers = (await (await fetch('makers.json')).json()).makers;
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

/* sure: makers who quote it, so they do make it. turn: each one's place in the draw, the same while a box is on screen */
export function findMakers(types, sure, turn) {
  return makers.filter(m => sure.has(m.id) || types.some(t => t in m.types)).map(m => {
    const figs = types.map(t => m.types[t]).filter(Boolean);
    return { m, moq: figs.find(f => f.stated) || [...figs].sort((a, b) => a.v - b.v)[0] || null };
  }).sort((a, b) => turn(a.m.id) - turn(b.m.id));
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
