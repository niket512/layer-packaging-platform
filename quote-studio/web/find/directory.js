/* The real Bengaluru box makers (makers.json, taken from snaplogo.in/lp/box-makers). A maker is listed for what
   the box is made of, and for nothing else: quantity, print, finish and dates are for the maker to answer.
   The order here is chance, never paid; the page puts those with an instant quote above it. */

import { track, sendNow } from './track.js';

export const PAGE = 'https://snaplogo.in/lp/box-makers';
export const HERE = location.host.replace(/^www\./, '');          // what a message to a maker says they came from: the address this page is on
let makers = [];
export const count = () => makers.length;
export const every = () => makers;
export const maker = id => makers.find(m => m.id === id);
export async function loadMakers(url = '/find/makers.json') {
  makers = (await (await fetch(url)).json()).makers;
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
    const figs = types.map(t => m.types[t]).filter(f => f && f.v != null);
    return { m, moq: figs.find(f => f.stated) || [...figs].sort((a, b) => a.v - b.v)[0] || null };
  }).sort((a, b) => turn(a.m.id) - turn(b.m.id));
}

/* which maker a brand went to, for the admin page: the maker and the box, never a name, number or message */
export function recordContact(how, id, about) {
  const maker = makers.find(m => m.id === id);
  if (!maker) return;
  track('maker_contact', { maker: maker.name, maker_id: id, how, ...about });
  sendNow();
}
