/* What a brand types or attaches, read into the box's fields. /find/ and /suppliers/ read it the same way:
   words by the rules here, files by the model behind /api/find/read. */
import { readImage, readVideo } from '/shared/util.js';
import { DESIGN_WORDS, CITIES } from './model.js';

/* ---------- a sentence (rules standing in for the model) ---------- */
export function parseText(text, { demo = false, towns = [] } = {}) {
  const t = ' ' + text.toLowerCase() + ' ';
  const got = {};
  const size = t.match(/(\d+(?:\.\d+)?)\s*[x×*]\s*(\d+(?:\.\d+)?)\s*[x×*]\s*(\d+(?:\.\d+)?)\s*(mm|cm|inch(?:es)?|in\b)?/);
  if (size) {
    const k = size[4] === 'mm' ? 1 : size[4]?.startsWith('in') ? 25.4 : 10;
    const mm = [1, 2, 3].map(i => Math.min(1000, Math.max(10, Math.round(size[i] * k * 10) / 10)));
    // "jar is 7x7x9" is the item; otherwise it is the inside of the box
    const before = t.slice(0, size.index), after = t.slice(size.index + size[0].length);
    const item = /\b(jar|bottle|tin|item|product|piece|tube|tub|each)s?\s*(?:is|are|of|measures?|size|:|,|-)?\s*$/.test(before) || /^\s*(each|jar|bottle|tin|item|tube|tub)s?\b/.test(after);
    got[item ? 'my_dims' : 'inner_dims'] = mm;
    if (!demo && size[4]) got.unit = size[4] === 'mm' ? 'mm' : size[4].startsWith('in') ? 'in' : 'cm';
  }
  const count = t.match(/\b(?:set|pack) of\s*(\d{1,2})\b|\b(\d{1,2})\s*(?:per|in (?:a|each|one)) box\b/);
  if (count) got.count = +(count[1] || count[2]);
  const rest = (size ? t.replace(size[0], ' ') : t).replace(count ? count[0] : '', ' ').replace(/(\d),(\d{3})/g, '$1$2').replace(/\d\s*[- ]?ply/g, ' ');
  const code = DESIGN_WORDS.find(([r]) => r.test(t)); if (code) got.design = code[1];
  if (/\brigid\b/.test(t)) got.material = 'rigid'; else if (/mono ?carton|duplex/.test(t)) got.material = 'carton'; else if (/corrugated/.test(t)) got.material = 'corrugated';
  const qty = rest.match(/\b(\d+(?:\.\d+)?)\s*k\b|\b(\d{2,6})\b(?!\s*(?:ml|gsm|gm?|grams?|kg|mm|cm|weeks?|days?|colou?rs?)\b)/);
  if (qty) got.quantity = qty[1] ? Math.round(qty[1] * 1000) : +qty[2];
  const ply = t.match(/([357])\s*[- ]?ply/); if (ply) got.ply = +ply[1];
  const soon = t.match(/(\d{1,3})\s*(day|week|wk|month)/);
  if (soon) got.days = +soon[1] * ({ day: 1, month: 30 }[soon[2]] || 7);
  if (/no rush|no hurry|no deadline|flexible/.test(t)) got.days = 0;
  const city = [...CITIES, ...(demo ? [] : towns)].find(c => new RegExp(`\\b${c.toLowerCase()}\\b`).test(t)) || (/bangalore/.test(t) ? 'Bengaluru' : /bombay/.test(t) ? 'Mumbai' : null);
  if (city) got.city = city;
  const colour = [[/\bblack\b|\bink\b|\bnavy\b/, '#172036'], [/\bblue\b/, '#2D4F7C'], [/\brust\b|\bred\b|\borange\b/, '#b94508'], [/\bgreen\b/, '#17794F'], [/\bpink\b|\bblush\b/, '#E7A1A1']].find(([r]) => r.test(t));
  if (colour) { got.colour = colour[1]; got.print_look = 'full'; }
  if (/\bwhite\b/.test(t)) got.board_colour = 'white'; else if (/\bkraft\b|\bbrown\b/.test(t)) got.board_colour = 'kraft';
  if (/no print|plain box|plain boxes|unprinted/.test(t)) got.print_look = 'none';
  else if (/all over|full print|full colou?r|fully printed/.test(t)) got.print_look = 'full';
  else if (/logo/.test(t)) got.print_look = 'logo';
  const method = !demo && t.match(/\b(offset|flexo)(?:graphic)?\b|\b(digital|screen)[ -]?print/);
  if (method) got.print_method = method[1] || method[2];
  if (/matte/.test(t)) got.finish = 'matte_lam'; else if (/gloss/.test(t)) got.finish = 'gloss_lam'; else if (/varnish/.test(t)) got.finish = 'varnish';
  const extras = Object.entries({ foil: /\bfoil/, spot_uv: /spot ?uv/ }).filter(([, r]) => r.test(t)).map(([k]) => k);
  if (extras.length) got.extras = extras;
  const features = Object.entries({ window: /window(?! carton)/, handle_holes: /handle holes?/, tear_strip: /tear/, vents: /\bvents?\b/ }).filter(([, r]) => r.test(t)).map(([k]) => k);
  if (features.length) got.features = features;
  if (/partition/.test(t)) got.insert = 'partition'; else if (/divider/.test(t)) got.insert = 'divider'; else if (/\bfoam\b/.test(t)) got.insert = 'foam';
  if (/\bshelf\b|\bshop\b|retail|in store/.test(t)) got.usage = 'retail'; else if (/courier|online|e-?commerce/.test(t)) got.usage = 'courier';
  else if (/\bas (a )?gifts?\b|for gifting|handed over/.test(t)) got.usage = 'gift'; else if (/\bin bulk\b|distributor|wholesale/.test(t)) got.usage = 'bulk';
  if (/not fragile|unbreakable/.test(t)) got.fragility = 'low'; else if (/fragile|breakable/.test(t)) got.fragility = 'high';
  return got;
}

/* ---------- their files ---------- */
const PDF_LIMIT = 12 * 1024 * 1024;
const isPDF = f => f.type === 'application/pdf' || /\.pdf$/i.test(f.name);
const isVideo = f => /^video\//.test(f.type) || /\.(mp4|mov|m4v|webm|3gp)$/i.test(f.name);
const asDataURL = file => new Promise((ok, no) => {
  const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = () => no(new Error(`Couldn’t open ${file.name}`)); r.readAsDataURL(file);
});
export async function prepare(file) {
  if (isPDF(file)) {
    if (file.size > PDF_LIMIT) throw new Error(`${file.name} is larger than 12 MB`);
    return { name: file.name, data_url: (await asDataURL(file)).replace(/^data:[^;,]*/, 'data:application/pdf') };
  }
  if (isVideo(file)) return { name: file.name, data_url: (await readVideo(file, 1280)).data_url, video: true };
  return { name: file.name, data_url: (await readImage(file, 1600)).data_url };
}
/* what their files say that the makers' own page would ask */
export function fileFields(r, material, options) {
  const out = {};
  const board = String(r.board || ''), mm = board.match(/(\d(?:\.\d)?)\s*mm/i), gsm = board.match(/(\d{3})\s*gsm/i), ply = board.match(/([357])\s*-?\s*ply/i);
  if (material === 'rigid' && mm && options.materials.rigid?.greyboard_mm.includes(+mm[1])) out.greyboard_mm = +mm[1];
  if (material === 'carton' && gsm) out.carton_gsm = +gsm[1];
  if (material === 'corrugated' && ply) out.ply = +ply[1];
  const card = [[/grey/i, 'gd2'], [/white[ -]?back/i, 'wb'], [/fbb/i, 'fbb'], [/kraft/i, 'kraft']].find(([rx]) => rx.test(board));
  if (material === 'carton' && card) out.carton_board = card[1];
  const finish = String(r.finish || ''), coat = /soft/i.test(finish) ? 'soft_touch' : /mat/i.test(finish) ? 'matte_lam' : /gloss/i.test(finish) ? 'gloss_lam' : null;
  if (coat) out.finish = coat;
  return out;
}
/* what their files say about print, as one of the factory page's three looks */
export const lookIn = text => !text ? null : /no print|unprinted|plain/i.test(text) ? 'none' : /full|cmyk|[34] ?colou?r|multi/i.test(text) ? 'full'
  : /(one|two|single|[12]) ?colou?r|logo/i.test(text) ? 'logo' : null;
