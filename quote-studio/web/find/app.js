/* An assistant workspace: say what goes in the box, answer what Quote Studio's brand page asks (size, quantity,
   print), get a recommended box and material with reasons, ask up to 3 makers, follow the order. The rules, designs and dielines are Quote Studio's engine, checked against its demo
   factories. The only prices are makers' own instant quotes. The "assistant" is a few rules, and replies are
   played by hand. Nothing is sent, saved or charged. */
import { boxArtViewer, drawBox } from '/shared/boxart.js';
import { renderBrandDieline, rigidParts } from '/shared/dieline.js';
import { esc, readImage, readVideo } from '/shared/util.js';
import { $, fmt, day, cm, loadCatalog, recommend, readFiles, quotesFor, dielineFor, DESIGN_WORDS, CITIES, transit,
  PRINTS, USAGE, USED, UNITS, EXTRAS, FEATURES, PRODUCTION } from './model.js';
import { PAGE, TYPE_WORDS, typesFor, findMakers, loadMakers, count, maker, recordContact } from './directory.js';
import { share, shared } from './share.js';
const DEMO = new URLSearchParams(location.search).has('demo');        // ?demo: the old sample factories and order steps
// other places a brand may name for delivery: kept as said (the real makers are all in Bengaluru)
const TOWNS = ['Ahmedabad', 'Chandigarh', 'Coimbatore', 'Gurgaon', 'Gurugram', 'Hosur', 'Indore', 'Jaipur', 'Kochi', 'Kolkata', 'Lucknow', 'Mysuru', 'Nagpur', 'Noida', 'Surat'];

let catalog, designs, families, options;
try {
  const [c, d, o] = await loadCatalog(DEMO);
  if (!DEMO) await loadMakers();
  catalog = c; options = o; families = d.families; designs = Object.fromEntries(d.designs.map(x => [x.code, x]));
} catch (e) {
  $('thread').innerHTML = `<div class="hero"><h1>Can’t reach the server</h1><p>Start the server (python3 backend/server.py) and reload. ${esc(e.message)}</p></div>`;
  throw e;
}
const E = catalog.enums;
const familyList = Array.isArray(families) ? families : Object.entries(families).map(([key, v]) => ({ key, ...v }));
const familyOf = k => familyList.find(f => f.key === k);
const PICK_FAMILIES = familyList.map(f => f.key).filter(k => k !== 'insert');    // inserts are chosen under Print, not as the box
const MATERIALS = ['corrugated', 'carton', 'rigid'].filter(m => options.materials[m]);
const makes = (mat, code) => options.materials[mat]?.designs.includes(code);
const OWN_PAPERS = 'custom_job', LAYER_RANGE = [[60, 500], [10, 45]];       // the studio's limits: GSM, then BF
const ADVANCED = ['ply', 'flute', 'strength', 'board_colour', 'kraft_shade', 'inside_wrap', 'lam_sides', 'backing', 'carton_board', 'carton_gsm', 'greyboard_mm', 'wrap', 'closure', 'pantone',
  'print_method', 'print_colours', 'print_sides', 'finish', 'extras', 'features', 'insert', 'custom_grade'];
const CARRIED = ['finish', 'extras', 'features', 'print_sides'];                  // survive a change of material
const inFamily = k => Object.values(designs).filter(d => d.family === k && MATERIALS.some(m => makes(m, d.code)));
// in the design picker every rigid style sits under one "Rigid box"
const RIGID_FAMILIES = PICK_FAMILIES.filter(k => k.startsWith('rigid'));
const CHIPS = [...PICK_FAMILIES.filter(k => !RIGID_FAMILIES.includes(k)).map(k => [k, familyOf(k).label]), ...(RIGID_FAMILIES.length ? [['rigid', 'Rigid box']] : [])];
const inChip = k => k === 'rigid' ? RIGID_FAMILIES.flatMap(inFamily) : inFamily(k);
/* a material they chose (or a rigid box) keeps to its own designs, as the factory page does: picking one never changes it back */
const offered = k => {
  const mat = S.f.material || (material() === 'rigid' ? 'rigid' : null);
  return inChip(k).filter(d => !mat || makes(mat, d.code));
};

const ORDER_STAGES = ['Sample', 'Artwork proof', 'Place order', 'Making', 'Arrival', 'Next order'];
const AT = { sample: 0, sampling: 0, check: 0, proofwait: 1, proof: 1, confirm: 2, production: 3, delivered: 4, done: 5 };
/* f: what the brand set itself. rec: what we recommend for it. */
const FRESH = {
  phase: 'ask', view: 'brand', thread: [], text: '', product: null, answers: {}, f: {}, rec: null,
  sizeBy: null, sizeOf: DEMO ? 'item' : 'box', typed: ['', '', ''], asked: null, unit: DEMO ? 'cm' : 'in',   // Quote Studio starts in inches
  city: DEMO ? 'Mumbai' : 'Bengaluru', cityGiven: !DEMO, days: 0,      // real makers: Bengaluru only for now
  colour: '#2D4F7C', logo: null, logoName: '',
  unpicked: [], declined: [], asks: [], repeat: null, name: '', phone: '', seed: 0,
  makerId: null, stage: null, sampled: false, round: 1, checks: {}, note: '', step: 0, problem: '', monthly: null, factoryId: null,
  own: null,                                              // the design they already have: its files and what they say
  kind: null,                                             // straight to the makers: rigid, corrugated or mono carton
};
if (DEMO) $('ownAttach').hidden = true;
const S = structuredClone(FRESH);
let orders = [{ id: 1, state: null }], current = 1, nextId = 2;

/* the panel's own state: what you're looking at, not what you ordered */
const UI = { family: null, picking: false, show: '3d', closed: false, rigidTab: 'wrap', allDesigns: false, draft: null, workingUntil: 0 };
// the settings behind each recommended line, all theirs to change
const EDIT_KEYS = {
  inner_dims: ['inner_dims'], material: ['material', 'backing', 'wrap', 'closure', 'inside_wrap', 'board_colour', 'kraft_shade'], insert: ['insert'],
  print_method: ['print_method', 'print_colours', 'print_sides'],
  board: ['ply', 'flute', 'strength', 'custom_grade', 'carton_board', 'carton_gsm', 'greyboard_mm'],
};
let who = {};                                             // your name and number, kept on this device
try { who = JSON.parse(localStorage.getItem('qs-who')) || {}; } catch { /* storage is off */ }

/* ---------- small helpers ---------- */
function toast(msg) {
  const t = $('toast'); t.textContent = msg; t.classList.add('show');
  clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove('show'), 2600);
}
const press = (act, v, on, inner, cls = '', extra = '') => `<button type="button" class="${cls}" data-act="${act}" data-v="${v}" aria-pressed="${!!on}" ${extra}>${inner}</button>`;
const btn = (act, label, cls = '', v = '', off = false) => `<button type="button" class="btn ${cls}" data-act="${act}" data-v="${v}" ${off ? 'disabled' : ''}>${label}</button>`;
const say = (text, t = 'bot', name = '') => S.thread.push({ t, text, name });
function put(t) { S.thread = S.thread.filter(e => e.t !== t); S.thread.push({ t }); }      // a card moves to the latest spot
const recOf = (s = S) => s.rec || (s.phase === 'own' ? s.own?.rec : null) || null;      // their design's own, when they sent one
const spec = (s = S) => recOf(s)?.spec || {};
const sized = d => d.map(v => +(v / UNITS[S.unit]).toFixed(2)).join(' × ') + ' ' + S.unit;
const val = (k, s = S) => s.f[k] ?? spec(s)[k];                                        // yours, else our recommendation
const design = (s = S) => designs[val('design', s)] || designs['0427'];
const dims = () => val('inner_dims') || [120, 100, 90];
const qty = (s = S) => val('quantity', s) || 1000;
const material = () => val('material') || 'corrugated';
const hasDesign = () => !!S.f.design;                                                     // the design is theirs to pick
const look_ = () => val('print_look') || 'logo';
const part = key => S.rec?.parts.find(p => p.key === key);
const plainWhy = w => w.replace(/^Does not make this style.*/, 'Doesn’t make this design').replace(/^Does not /, 'Doesn’t ');

/* ---------- what only the brand can say ---------- */
const question = key => S.rec?.questions.find(q => q.key === key);
/* how we know the size: typed, a standard size picked, the maker will measure a sample, or only a typical one */
function sizeState(s = S) {
  if (s.f.inner_dims || s.answers.my_dims) return 'typed';
  if (!DEMO) return null;                                 // the size is typed, never assumed
  if (s.sizeBy === 'sample' || s.sizeBy === 'unsure') return s.sizeBy;
  return s.answers.variant && !s.rec?.product.generic ? 'picked' : null;
}
const sizeOk = () => ['typed', 'picked', 'sample'].includes(sizeState());
/* asked before recommending: what the brand page asks first, what it's used for and how heavy. ?demo keeps its own three */
const NEEDS = DEMO ? { size: 'size', quantity: 'quantity', print_look: 'print' } : { usage: 'use', weight: 'weight' };
function missing() {
  if (S.skipped) return [];
  const has = DEMO ? { size: sizeState(), quantity: S.f.quantity, print_look: S.f.print_look } : { usage: S.f.usage, weight: S.answers.weight };
  return Object.keys(NEEDS).filter(k => !has[k]);
}
const STEP_MS = 220;
const STEPS = ['Reading your request', 'Sizing the box', 'Engineering the board', 'Checking factories'];
const working = () => Math.max(0, UI.workingUntil - Date.now());
function showRec() {
  if (S.phase !== 'need') return;
  S.phase = 'rec';
  S.thread = S.thread.filter(e => e.t !== 'need');
  put('rec');
  UI.workingUntil = Date.now() + STEPS.length * STEP_MS;
  setTimeout(() => render('rec'), STEPS.length * STEP_MS + 20);       // the steps make way for the answer
}
/* a typed size counts once all three sides are in */
function applyTyped() {
  const mm = S.typed.map(v => Math.round(Math.min(1500, Math.max(10, parseFloat(v) * UNITS[S.unit])) * 10) / 10);
  if (!mm.every(v => v > 0)) return false;
  const [to, from] = S.sizeOf === 'box' ? [S.f, S.answers] : [S.answers, S.f];
  const key = S.sizeOf === 'box' ? 'inner_dims' : 'my_dims';
  if (String(to[key]) === String(mm)) return false;
  to[key] = mm; delete from[S.sizeOf === 'box' ? 'my_dims' : 'inner_dims']; S.sizeBy = null;
  return true;
}
function clearSize() { delete S.answers.my_dims; delete S.f.inner_dims; S.sizeBy = null; S.typed = ['', '', '']; }
/* a different product: its questions and size start again; how many and how it looks still stand */
function switchProduct(id) {
  if (S.phase === 'quotes') withdraw();
  UI.draft = null; UI.picking = false; UI.family = null; S.product = id; S.text = ''; S.answers = {}; clearSize(); delete S.f.design; delete S.f.material;
  S.thread = S.thread.filter(e => !['need', 'rec', 'results'].includes(e.t));
  begin();
}

/* ---------- recommending ---------- */
let seq = 0, pending = Promise.resolve(), busy = false;
function refresh(follow = false) {
  const mine = ++seq; busy = true;
  pending = recommend(structuredClone({ text: S.text, usecase: S.product, answers: S.answers, fields: S.f, any_maker: !DEMO })).then(res => {
    if (mine !== seq) return;
    S.rec = res; busy = false;
    S.product = res.product.id;
    for (const q of res.questions) if (q.own && ['variant', 'count', 'fragility', 'weight'].includes(q.key)) S.answers[q.key] = q.value;
    if (S.f.design && res.spec.design !== S.f.design) {
      delete S.f.design; toast(res.design_problem || 'Your design can’t be made in this board. Pick another.');
    }
    if (S.phase === 'need') {
      const m = missing();
      if (!m.length) { showRec(); follow = 'rec'; }               // nothing left to ask
      else S.asked = S.asked || m;
    }
    render(follow);
  }).catch(e => { if (mine === seq) { busy = false; toast(e.message); render(); } });
  return pending;
}
const inHand = q => 2 + q.lead_days + transit(S.city);                  // a day each to confirm and proof, then make and ship
function boardText(q) {
  if (q.route === 'card') return `${q.carton_gsm} GSM ${(E.carton_board[q.carton_board] || 'card').toLowerCase()}`;
  if (q.route?.startsWith('rigid')) return `${q.greyboard_mm} mm greyboard`;
  return `${q.ply}-ply ${q.flute}-flute${q.route === 'litholam' ? ', laminated' : ''}`;
}
const printText = q => q.print_method && q.print_method !== 'none' ? `${E.print_method[q.print_method].split(',')[0].toLowerCase()} print` : 'no print';
/* which factories can take it. Order: how well the quantity suits their run, then delivery date. Never price. */
const mix = text => [...text].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261);
function match() {
  const need = S.days && S.cityGiven ? S.days : Infinity, ok = [], out = [];
  for (const q of S.rec?.makers || []) {
    if (S.repeat && q.id !== S.repeat.maker) continue;                  // a reorder goes back to the same factory
    if (S.declined.includes(q.id)) out.push([q, 'Turned this order down']);
    else if (!q.can) out.push([q, q.why.map(plainWhy).join(', ')]);
    else if (inHand(q) > need) out.push([q, `Can’t deliver before ${day(inHand(q))}`]);
    else ok.push(q);
  }
  ok.sort((a, b) => a.fit - b.fit || a.lead_days - b.lead_days);
  const turn = q => mix(`${S.seed}:${q.id}`), ranked = [];
  while (ok.length) {                                   // within 3 days of each other they're equals, and take turns
    const n = ok.filter(q => q.fit === ok[0].fit && q.lead_days - ok[0].lead_days <= 3).length;
    ranked.push(...ok.splice(0, n).sort((a, b) => turn(a) - turn(b)));
  }
  ranked.slice(3).forEach(q => out.unshift([q, 'Can do it too. A request goes to 3 at most']));
  return { shown: ranked.slice(0, 3), ranked, out, can: ranked.length };
}
/* one line on each: what sets it apart from the others shown */
function tags(shown) {
  const out = {}, years = q => !q.years ? -1 : /More/.test(q.years) ? 10 : /Less/.test(q.years) ? 0 : parseInt(q.years, 10);
  const usual = spec().print_method;
  for (const q of shown) if (q.print_method && q.print_method !== 'none' && q.print_method !== usual) out[q.id] = `Prints ${E.print_method[q.print_method].split(/[ ,]/)[0].toLowerCase()}`;
  if (shown.length < 2) return out;
  const only = (label, score) => {
    const best = Math.min(...shown.map(score)), won = shown.filter(q => score(q) === best);
    if (won.length === 1) out[won[0].id] ||= label;
  };
  only('Soonest', q => q.lead_days);
  only('Takes small runs', q => q.min_qty);
  only('Longest running', q => -years(q));
  return out;
}
const picked = () => match().shown.filter(q => !S.unpicked.includes(q.id));

/* ---------- changing the box ---------- */
/* keep what the brand set consistent with the design and what it's made of */
function normalise(changedKey) {
  const f = S.f;
  const dropBoard = () => ADVANCED.filter(k => !CARRIED.includes(k)).forEach(k => delete f[k]);
  if (changedKey === 'material') {
    if (f.design && f.material && !makes(f.material, f.design)) delete f.design;
    dropBoard();
  }
  if (changedKey === 'design') {
    if (f.design && f.material && !makes(f.material, f.design)) { delete f.material; dropBoard(); }
  }
  if (changedKey === 'ply') { delete f.flute; if (f.strength === OWN_PAPERS) delete f.strength; }      // their layers were for that ply
  if (changedKey === 'ply' || (changedKey === 'strength' && f.strength !== OWN_PAPERS)) delete f.custom_grade;
  if (changedKey === 'carton_board') delete f.carton_gsm;
  if (changedKey === 'backing') { delete f.carton_board; delete f.carton_gsm; }
  if (changedKey === 'print_look') { delete f.print_colours; if (f.print_look === 'none') delete f.print_method; }
}
function setField(k, v) {
  if (v === undefined) delete S.f[k]; else S.f[k] = v;
  normalise(k);
  specChanged();
}
function setAnswer(k, v) { S.answers[k] = v; specChanged(); }
/* anything already asked for is out of date once the box changes */
function specChanged() {
  if (S.phase === 'own') { const at = S; render(); return void suggestBoard(at).then(() => render()); }
  if (S.phase === 'browse') return render();
  if (S.phase === 'quotes') withdraw();
  refresh(); render();
}
function withdraw() {
  S.asks = []; S.declined = []; S.view = 'brand';
  S.thread = S.thread.filter(e => e.t !== 'quotes' && !e.replies);
  say('That changes the box, so I’ve withdrawn the requests. Check the makers again.');
  S.phase = 'results'; put('rec'); put('results');
}

/* ---------- reading a sentence (rules standing in for the model) ---------- */
function parse(text) {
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
    if (!DEMO && size[4]) got.unit = size[4] === 'mm' ? 'mm' : size[4].startsWith('in') ? 'in' : 'cm';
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
  const city = [...CITIES, ...(DEMO ? [] : TOWNS)].find(c => new RegExp(`\\b${c.toLowerCase()}\\b`).test(t)) || (/bangalore/.test(t) ? 'Bengaluru' : /bombay/.test(t) ? 'Mumbai' : null);
  if (city) got.city = city;
  if (!DEMO && got.city && got.city !== 'Bengaluru') toast('Our makers are in Bengaluru');
  const colour = [[/\bblack\b|\bink\b|\bnavy\b/, '#172036'], [/\bblue\b/, '#2D4F7C'], [/\brust\b|\bred\b|\borange\b/, '#b94508'], [/\bgreen\b/, '#17794F'], [/\bpink\b|\bblush\b/, '#E7A1A1']].find(([r]) => r.test(t));
  if (colour) { got.colour = colour[1]; got.print_look = 'full'; }
  if (/\bwhite\b/.test(t)) got.board_colour = 'white'; else if (/\bkraft\b|\bbrown\b/.test(t)) got.board_colour = 'kraft';
  if (/no print|plain box|plain boxes|unprinted/.test(t)) got.print_look = 'none';
  else if (/all over|full print|full colou?r|fully printed/.test(t)) got.print_look = 'full';
  else if (/logo/.test(t)) got.print_look = 'logo';
  const method = !DEMO && t.match(/\b(offset|flexo)(?:graphic)?\b|\b(digital|screen)[ -]?print/);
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
function apply(got) {
  const f = S.f;
  if (got.design) { f.design = got.design; normalise('design'); }
  if (got.material && got.material !== f.material) { f.material = got.material; normalise('material'); }
  for (const k of ['inner_dims', 'quantity', 'usage', 'print_look', 'print_method', 'board_colour', 'ply', 'finish', 'extras', 'features', 'insert'])
    if (got[k] !== undefined) f[k] = got[k];
  if (got.ply) delete f.flute;
  if (got.inner_dims) { delete S.answers.my_dims; S.sizeBy = null; }
  if (got.my_dims) { delete f.inner_dims; S.answers.my_dims = got.my_dims; S.sizeBy = null; }
  if (got.count) S.answers.count = got.count;
  if (got.fragility) S.answers.fragility = got.fragility;
  if (got.city !== undefined) { S.city = got.city; S.cityGiven = true; }
  for (const k of ['days', 'colour', 'unit']) if (got[k] !== undefined) S[k] = got[k];
}
/* ask for what's missing; recommend once we have it */
function begin() {
  S.seed ||= 1 + Math.floor(Math.random() * 1e9);       // whose turn it is among equals: fixed for this box
  S.phase = 'need'; S.asked = null; S.skipped = false;
  put('need');
  refresh(true);
}
function start(text) {
  say(text, 'you');
  S.text = text;
  apply(parse(text));
  begin();
}

/* ---------- a design they already have: read it, ask only what's missing, then the makers ---------- */
const OWN_MATERIAL = { rigid: 'rigid', mailer: 'corrugated', shipping: 'corrugated' };       // the rest are card
const PDF_LIMIT = 12 * 1024 * 1024;
const isPDF = f => f.type === 'application/pdf' || /\.pdf$/i.test(f.name);
const isVideo = f => /^video\//.test(f.type) || /\.(mp4|mov|m4v|webm|3gp)$/i.test(f.name);
const asDataURL = file => new Promise((ok, no) => {
  const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = () => no(new Error(`Couldn’t open ${file.name}`)); r.readAsDataURL(file);
});
async function prepare(file) {
  if (isPDF(file)) {
    if (file.size > PDF_LIMIT) throw new Error(`${file.name} is larger than 12 MB`);
    return { name: file.name, data_url: (await asDataURL(file)).replace(/^data:[^;,]*/, 'data:application/pdf') };
  }
  if (isVideo(file)) return { name: file.name, data_url: (await readVideo(file, 1280)).data_url, video: true };
  return { name: file.name, data_url: (await readImage(file, 1600)).data_url };
}
/* board and why, only when their files don't name one */
/* what their files say that the makers' own page would ask */
function fileFields(o) {
  const r = o.read, material = OWN_SPEC[o.type]?.material, out = {};
  const board = String(r.board || ''), mm = board.match(/(\d(?:\.\d)?)\s*mm/i), gsm = board.match(/(\d{3})\s*gsm/i), ply = board.match(/([357])\s*-?\s*ply/i);
  if (o.type === 'rigid' && mm) out.greyboard_mm = (+mm[1]).toFixed(1);
  if (o.type === 'mono' && gsm) out.carton_gsm = +gsm[1];
  if (material === 'corrugated' && ply) out.ply = +ply[1];
  const card = [[/grey/i, 'gd2'], [/white[ -]?back/i, 'wb'], [/fbb/i, 'fbb'], [/kraft/i, 'kraft']].find(([rx]) => rx.test(board));
  if (o.type === 'mono' && card) out.carton_board = card[1];
  const finish = String(r.finish || ''), coat = /soft/i.test(finish) ? 'soft_touch' : /mat/i.test(finish) ? 'matte_lam' : /gloss/i.test(finish) ? 'gloss_lam' : null;
  if (coat) out.finish = coat;
  return out;
}
/* what they picked for their design, over what the files say */
const ownPicks = s => Object.fromEntries(SAID.filter(k => s.f[k] !== undefined).map(k => [k, s.f[k]]));
/* the board we'd use for their design, and every value the inputs start from */
async function suggestBoard(s) {
  const o = s.own, base = OWN_SPEC[o.type], turn = o.turn = (o.turn || 0) + 1;
  if (!o.type || (!base && o.read.board)) { o.board = o.rec = null; return; }
  const size = o.size.map(Number);
  const fields = { material: base?.material || OWN_MATERIAL[o.type] || 'carton', print_look: s.f.print_look || 'full', quantity: s.f.quantity || 1000,
    ...(base ? { design: base.design, ...(size.every(v => v >= 10 && v <= 1500) ? { inner_dims: size } : {}), ...fileFields(o), ...ownPicks(s) } : {}) };
  try {
    const r = await recommend({ text: o.read.for || o.read.what || '', any_maker: true, fields });
    if (turn !== o.turn) return;                              // they've changed something since
    const p = r.parts.find(x => x.key === 'board');
    o.board = p ? { value: p.value, spec: p.spec, why: p.why } : null;
    o.rec = base ? r : null;
  } catch { /* the maker suggests one */ }
}
const ownFiles = new Map();                                // own id -> the files themselves, to send with the box
async function readOwn(list) {
  if (list.length > 4) return toast('Attach up to 4 files');
  if (S.phase !== 'ask') addOrder(FRESH);
  const id = `own-${Date.now()}`;
  ownFiles.set(id, list);
  S.phase = 'own';
  S.own = { id, names: list.map(f => f.name), busy: true, type: '', size: ['', '', ''], read: { features: [] }, board: null, failed: '' };
  put('own'); render(true);
  const state = () => S.own?.id === id ? S : orders.find(o => o.state?.own?.id === id)?.state;   // they may have switched box
  let read = null, failed = '';
  try {
    const files = [];
    for (const f of list) files.push(await prepare(f));
    const r = await readFiles(files);
    read = r.read;
    if (!read) failed = r.why === 'off' ? 'I can’t read files right now.' : 'I couldn’t read these files.';
  } catch (e) { failed = e.message; }
  const s = state();
  if (!s) return;
  s.own.failed = failed;
  if (read) {
    if (read.what) read.what = read.what[0].toUpperCase() + read.what.slice(1);
    s.own.read = read;
    s.own.type = read.type || '';
    if (read.size_mm) s.own.size = read.size_mm.map(String);
    if (read.quantity) s.f.quantity = read.quantity;
    const look = lookIn(read.print);
    if (look) s.f.print_look = look;
    await suggestBoard(s);
  }
  s.own.busy = false;
  render(s === S);
}
/* what their files say about print, as one of the factory page's three looks */
const lookIn = text => !text ? null : /no print|unprinted|plain/i.test(text) ? 'none' : /full|cmyk|[34] ?colou?r|multi/i.test(text) ? 'full'
  : /(one|two|single|[12]) ?colou?r|logo/i.test(text) ? 'logo' : null;
const ownReady = () => !!(S.own.type && S.f.quantity && S.own.size.every(v => +v > 0));
const typedSize = () => { const mm = S.own.size.map(Number); return mm.every(v => v > 0) ? mm : null; };
function ownCard() {
  const o = S.own, r = o.read;
  const files = `<div class="files">${o.names.map(n => `<span>${esc(n)}</span>`).join('')}</div>`;
  if (o.busy) return `<div class="card own">${files}<p class="thinking">Reading your files…</p></div>`;
  const handle = r.features.some(f => /handle/i.test(f));
  const board = r.board ? esc(r.board) : o.board ? `<b>${esc(o.board.value)}</b> <small class="yours">my suggestion</small>
    <p>${esc(o.board.why)}${handle ? ' It carries by its handle, so test the sample with it full.' : ''}</p>` : '';
  const rows = [['For', esc(r.for || '')], ['Board', board], ['Paper', esc(r.paper || '')], ['Print', esc(r.print || '')], ['Finish', esc(r.finish || '')],
    ['Insert', esc(r.insert || '')], ['Features', esc(r.features.join(', '))], ['Die', r.custom_die ? 'Custom shape. The maker draws it and sends a sample.' : '']];
  const edit = !!(OWN_SPEC[o.type] && o.rec);                // a box type we price: its board and print are inputs
  const own = edit ? ownInputs() : null, first = o.type === 'rigid';
  const picks = keys => rows.filter(([k, v]) => v && keys.includes(k)).map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('');
  const absent = [!r.board && 'board', !r.finish && 'finish', DEMO && !r.insert && o.type === 'rigid' && 'insert'].filter(Boolean);
  return `<div class="card own">${files}
    <div class="card-h"><b>${esc(o.failed ? o.failed : r.what || 'Your box')}</b></div>
    <dl class="picks">
      <div><dt>Box type</dt><dd><select id="q-owntype" data-owntype aria-label="Box type">${o.type ? '' : '<option value="">Choose one</option>'}${Object.entries(TYPE_WORDS).map(([k, [w]]) => `<option value="${k}" ${o.type === k ? 'selected' : ''}>${w[0].toUpperCase()}${w.slice(1)}</option>`).join('')}</select></dd></div>
      ${picks(edit ? ['For'] : ['For', 'Print', 'Finish'])}
    </dl>
    ${block('How should it be printed?', `<div class="seg">${asChoices(PRINTS).map(p => press('need', `print_look:${p.id}`, S.f.print_look === p.id, p.label)).join('')}</div>`)}
    <dl class="picks">
      ${edit ? own.look + (first ? own.board : '') : ''}
      <div><dt>Size</dt><dd><div class="size">${['Length', 'Width', 'Height'].map((n, i) => `<input id="q-own${i}" data-ownsize="${i}" type="number" inputmode="decimal" min="0" step="any" placeholder="${n}" aria-label="${n} in ${S.unit}" value="${esc(o.size[i] === '' ? '' : +(o.size[i] / UNITS[S.unit]).toFixed(2))}">`).join('<span>×</span>')}${unitPick()}</div>
        <small class="${r.size_mm ? 'yours' : 'warn'}">${r.size_mm ? `from your PDF${r.size_is ? `, ${r.size_is}` : ''}: check it` : 'type it from your drawing'}</small></dd></div>
      ${edit ? (first ? '' : own.board) + picks(['Paper', ...(material() === 'rigid' ? [] : ['Insert']), 'Features', 'Die']) : picks(['Board', 'Paper', 'Insert', 'Features', 'Die'])}
    </dl>
    ${!o.failed && absent.length ? `<p class="small warn-line">Not in your files: ${absent.join(', ')}.</p>` : ''}
    ${block('How many boxes?', `<div class="seg">${[250, 500, 1000, 2000, 5000].map(v => press('need', `quantity:${v}`, S.f.quantity === v, fmt(v))).join('')}<input class="qty" id="q-quantity" data-num="quantity" type="number" inputmode="numeric" min="50" step="50" placeholder="Other" aria-label="Number of boxes" value="${S.f.quantity || ''}"></div>`)}
    ${ownReady() ? '' : `<p class="small muted">${o.type ? 'Fill the size and how many to see makers.' : 'Pick the box type, size and how many to see makers.'}</p>`}</div>`;
}
/* the same inputs a typed box has; what the files say stays in sight beside them */
function ownInputs() {
  const o = S.own, r = o.read;
  const said = v => v ? `<span class="small muted">In your files: ${esc(v)}</span>` : '';
  const row = (label, body) => `<div><dt>${label}</dt><dd>${body}</dd></div>`;
  const mine = BOARD_KEYS.some(k => S.f[k] !== undefined);
  const board = row('Board', `${said(r.board)}<div class="values">${control('board')}</div>
      ${o.board?.spec && !layered() ? `<span class="spec">${esc(o.board.spec)}</span>` : ''}
      <small class="yours">${mine ? 'your choice' : r.board ? 'used for the instant quote' : 'my suggestion'}</small>`);
  const look = (S.f.print_look && S.f.print_look !== 'none' ? row('Printing', `${said(r.print)}<div class="values">${control('print_method')}</div>${namedMethod(true)}`) : '')
    + row('Finish', `${said(r.finish)}<div class="values">${pickList('finish', options.finishes, v => v === 'none' ? (r.finish ? 'Not in the quote' : 'No finish') : E.finish[v], val('finish') || 'none', 'Finish')}${material() === 'carton' && LAMINATED.includes(val('finish')) ? field('Laminated', choose('lam_sides', 'outside', 'Lamination sides')) : ''}</div>`);
  return { board, look };
}
const ownSearch = () => ({ types: S.own.type === 'die_cut' ? ['die_cut', 'mono'] : [S.own.type], qty: qty(), print: null, finishes: [], ply: 0,
  need: S.days || Infinity, travel: transit(S.city) });
function ownMessage(m, q, linked) {        // linked: the link already holds all their files
  const o = S.own, r = o.read, [one] = TYPE_WORDS[o.type], size = typedSize(), rigid = o.type === 'rigid';
  const picked = BOARD_KEYS.some(k => S.f[k] !== undefined);
  const ours = o.board && [o.board.value, o.board.spec].filter(Boolean).join(' · ');
  const board = picked && ours ? `• Board: ${ours}${r.board ? ` (my files say: ${r.board})` : ''}`
    : r.board ? `• Board: ${r.board}` : o.board && `• Board: ${o.board.value}, or tell me what you would use`;
  const method = S.f.print_method && E.print_method[S.f.print_method].split(',')[0];
  // what they chose here wins over the files, which are still quoted
  const changed = r.print && (S.f.print_colours || lookIn(r.print) !== (S.f.print_look || null));
  const asked = [changed ? PRINTS[S.f.print_look] : r.print || PRINTS[S.f.print_look], method].filter(Boolean).join(', ') + inkLines(k => S.f[k]);
  const printing = asked && changed ? `${asked} (my files say: ${r.print})` : asked;
  const finish = S.f.finish ? (S.f.finish === 'none' ? 'None' : E.finish[S.f.finish]) : r.finish;
  return [`Hi ${m.name} team, I found you on ${PAGE}`, 'I have a design and would like a quote:',
    `• Box: ${!r.what ? one : r.what.toLowerCase() === one.toLowerCase() ? r.what : `${r.what} (${one})`}`, r.for && `• For: ${r.for}`, `• Quantity: ${fmt(q.qty)}`,
    size ? `• Size: ${size.join(' × ')} mm${r.size_mm && r.size_is ? ` ${r.size_is}` : ''}` : '• Size: see my files',
    board, r.paper && `• Paper: ${r.paper}`, ...extraLines(rigid, k => S.f[k]),
    printing && `• Printing: ${printing}`, finish && `• Finish: ${finish}`, r.insert && !S.f.insert && `• Insert: ${r.insert}`,
    r.features.length && `• Features: ${r.features.join(', ')}`, r.custom_die && '• Custom die: please draw it and send a sample before printing',
    `• Deliver to: ${S.city}${S.days ? `, within ${S.days} days` : ''}`,
    !linked && `I’ll send my files in this chat: ${o.names.join(', ')}`,
    'Please share your rate per box, any die charge, your minimum order and lead time.'].filter(Boolean).join('\n');
}

/* ---------- straight to the makers, by kind of box ---------- */
const KINDS = {
  rigid: { label: 'Rigid', many: 'rigid boxes', types: ['rigid'], thumb: 'R-LID' },
  corrugated: { label: 'Corrugated', many: 'corrugated boxes', types: ['mailer', 'shipping'], thumb: '0427' },
  carton: { label: 'Mono carton', many: 'mono cartons', types: ['mono'], thumb: 'TUCK' },
};
const kindSearch = kind => ({ types: KINDS[kind].types, qty: S.f.quantity || Infinity, print: null, finishes: [], ply: 0,
  need: S.days || Infinity, travel: S.cityGiven ? transit(S.city) : 0 });
function kindMessage(m) {
  return [`Hi ${m.name} team, I found you on ${PAGE}`, `I’d like a quote for custom ${KINDS[S.kind].many}.`,
    S.f.quantity && `• Quantity: ${fmt(S.f.quantity)}`, S.cityGiven && `• Deliver to: ${S.city}${S.days ? `, within ${S.days} days` : ''}`,
    'Please share your rate per box, any die charge, your minimum order and lead time.'].filter(Boolean).join('\n');
}
function browseCard() {
  const kind = KINDS[S.kind], q = kindSearch(S.kind), { fits } = findMakers(q);
  return `<div class="card results"><div class="seg">${Object.entries(KINDS).map(([id, k]) => press('browse', id, id === S.kind, k.label)).join('')}</div>
    <div class="card-h"><b>${fits.length} makers of ${kind.many}${S.f.quantity ? ` for ${fmt(S.f.quantity)}` : ''}</b>${fits.length > LIST ? `<span>${LIST} shown</span>` : ''}</div>
    <p class="small muted">${served()} For instant quotes, type what goes inside below. WhatsApp opens with your message written; you press send.</p>
    <ol class="makers">${fits.slice(0, LIST).map(f => makerCard(f, q)).join('')}</ol>
    <p class="small muted"><a class="link" target="_blank" rel="noopener" href="${PAGE}?box=${q.types[0]}${S.f.quantity ? `&qty=${S.f.quantity}` : ''}">See the full list</a></p></div>`;
}

/* ---------- instant quotes: each maker's own, from its Quote Studio rate card, asked once for each box ---------- */
const quotes = new Map();
function quotesOf(ask) {                                  // undefined while we wait, null when we couldn't ask
  const key = JSON.stringify(ask);
  if (!quotes.has(key)) {
    quotes.set(key, undefined);
    quotesFor(ask).then(r => r.quotes, () => null).then(list => { quotes.set(key, list); render(); });
  }
  return quotes.get(key);
}
let shown = new Map();                                    // the quotes on screen, by maker
const BASIS = { factory: 'Their own rates', snaplogo: 'Snaplogo rates, they confirm' };
const rupees = v => v < 100 ? `₹${v.toFixed(2)}` : `₹${fmt(v)}`;
const quoteTag = (p, n) => `<div class="quote"><span class="cap">Instant quote</span><b>${rupees(p.per_box)} <small>a box, all-in</small></b>
  <p>₹${fmt(p.order)} for ${fmt(n)} boxes + ${p.gst_pct}% GST</p>
  <p class="small muted">${esc(p.priced)}<br>${p.below_min ? `Below their minimum: they check it · ` : ''}${BASIS[p.basis] || BASIS.snaplogo}</p></div>`;
const quoteLine = (m, q) => shown.has(m.id) ? `\nYour instant quote showed ${rupees(shown.get(m.id).per_box)} a box, all-in, for ${fmt(q.qty)}, priced as ${shown.get(m.id).priced}. Please confirm it, or give your rate for the spec above.` : '';
/* a brand's own design: its board and print where the files say, ours where they don't */
const BOARD_KEYS = ['backing', 'carton_board', 'carton_gsm', 'greyboard_mm', 'wrap', 'closure', 'inside_wrap', 'ply', 'flute', 'strength', 'board_colour', 'kraft_shade'];
const OWN_SPEC = {
  mailer: { design: '0427', material: 'corrugated' }, shipping: { design: '0201', material: 'corrugated' },
  mono: { design: 'TUCK', material: 'carton' }, rigid: { design: 'R-LID', material: 'rigid' },
};
function ownAsk() {
  const o = S.own, size = typedSize();
  if (!OWN_SPEC[o.type]) return { why: 'No instant quote for this box type. The makers price it from your files.' };
  if (!S.f.print_look) return { why: 'Pick how it should be printed to see instant quotes.' };
  if (!size) return { why: 'Type the size above to see instant quotes.' };
  const { design, material } = OWN_SPEC[o.type];
  const fields = { design, material, inner_dims: size, quantity: qty(), print_look: S.f.print_look, ...fileFields(o), ...ownPicks(S) };
  const prefer = Object.fromEntries(PREFER.filter(k => fields[k] === undefined && spec()[k] !== undefined).map(k => [k, spec()[k]]));
  return { fields, prefer, note: '' };
}
/* the box they have made up so far, as the factory's page would hold it */
const SAID = ['backing', 'carton_board', 'carton_gsm', 'greyboard_mm', 'wrap', 'closure', 'inside_wrap', 'ply', 'flute', 'strength', 'board_colour',
  'kraft_shade', 'print_method', 'print_colours', 'pantone', 'print_sides', 'lam_sides', 'finish', 'extras', 'features', 'insert', 'custom_grade'];
const PREFER = ['ply', 'flute', 'strength', 'carton_board', 'carton_gsm', 'greyboard_mm', 'print_method'];
function recAsk() {
  const fields = { design: val('design'), material: val('material') || 'corrugated', inner_dims: dims(), quantity: qty(), print_look: look_(),
    usage: val('usage') || S.rec.usage, weight_band: S.answers.weight || question('weight')?.value };
  for (const k of SAID) if (S.f[k] !== undefined) fields[k] = S.f[k];
  if (fields.material === 'rigid' && fields.insert === undefined && spec().insert && spec().insert !== 'none') fields.insert = spec().insert;
  // our recommended board and process, where they left them to us: a maker who can price those, does
  const prefer = Object.fromEntries(PREFER.filter(k => fields[k] === undefined && spec()[k] !== undefined).map(k => [k, spec()[k]]));
  return { fields, prefer, note: '' };
}
/* the lines under the board: what it is wrapped or coloured in, and what holds the item */
function extraLines(rigid, value) {
  const insert = value('insert');
  return [rigid && value('wrap') ? `• Wrap: ${E.wrap[value('wrap')]}` : '', rigid && value('closure') && value('closure') !== 'none' ? `• Closure: ${E.closure[value('closure')]}` : '',
    rigid && value('inside_wrap') && value('inside_wrap') !== 'none' ? `• Inside: ${E.inside_wrap[value('inside_wrap')]}` : '',
    !rigid && value('board_colour') === 'white' ? '• Board colour: White' : '',
    !rigid && value('kraft_shade') && value('kraft_shade') !== 'natural' ? `• Kraft shade: ${E.kraft_shade[value('kraft_shade')]}` : '',
    !DEMO && insert && insert !== 'none' ? `• Insert: ${E.insert[insert] || insert}` : '',
    value('lam_sides') === 'both' ? '• Lamination: both sides' : ''].filter(Boolean);
}
/* how many colours, which faces and whether the colour must match, after the print */
function inkLines(value) {
  const n = value('print_colours'), look = S.f.print_look;
  if (!look || look === 'none') return '';
  return `${look === 'logo' && n ? `, ${n} colour${n > 1 ? 's' : ''}` : ''}${value('print_sides') === 'both' ? ', outside and inside' : ''}${value('pantone') ? ', exact brand colour' : ''}`;
}
/* what to price now, or why not yet; then the quotes that came back */
function pricing() {
  const a = S.phase === 'own' ? ownAsk() : recAsk();
  if (a.why) return { line: a.why, list: [] };
  if ((a.fields.inner_dims || []).length !== 3 || !(qty() >= 50)) return { line: '', list: [] };
  const list = quotesOf({ fields: a.fields, prefer: a.prefer });
  if (list === undefined) return { line: 'Getting instant quotes…', list: [] };
  if (!list?.length) return { line: list ? 'No maker here quotes this box instantly. Ask them on WhatsApp.' : 'Couldn’t get instant quotes just now.', list: [] };
  return { line: `${list.length} maker${list.length > 1 ? 's quote' : ' quotes'} this instantly, first below. ${a.note}`, list };
}

const served = () => `${S.city === 'Bengaluru' || DEMO ? 'We serve Bengaluru for now.' : `Our makers are in Bengaluru. Your message asks for delivery to ${S.city}. ${press('homeCity', '', false, 'Use Bengaluru', 'link')}.`}${S.days ? ` Needed within ${S.days} days ${press('fixDate', '', false, 'Drop', 'link')}` : ''}`;

/* ---------- cards ---------- */
const asChoices = map => Object.entries(map).map(([id, label]) => ({ id, label }));
const block = (title, body) => `<div class="q-block"><b>${title}</b>${body}</div>`;
const closeChips = () => S.rec.product.close.length
  ? `<div class="seg close"><span class="small muted">Or is it</span>${S.rec.product.close.map(c => press('product', c.id, false, esc(c.label))).join('')}</div>` : '';
/* the size, asked as Quote Studio asks it: product or box inside, in the brand's unit */
const unitPick = () => `<div class="seg units">${Object.keys(UNITS).map(u => press('unit', u, S.unit === u, u)).join('')}</div>`;
function sizeField() {
  if (DEMO) return sampleSizeField();
  const box = S.sizeOf === 'box';
  return block('Size', `<div class="sizebar"><div class="seg">${press('sizeOf', 'box', box, 'Box inside')}${press('sizeOf', 'item', !box, 'Product size')}</div>${unitPick()}</div>
    <span class="small muted">${box ? 'The space inside the box, not your item’s size. We add nothing.' : 'One item. We add room and work out the box.'}</span>
    <div class="dims">${['Length', 'Width', 'Height'].map((n, i) => `<input id="q-size${i}" data-typed="${i}" type="number" inputmode="decimal" min="0" step="any" placeholder="${n}" aria-label="${n} in ${S.unit}" value="${esc(S.typed[i])}" enterkeyhint="done">`).join('')}</div>`);
}
/* the sample factories' page (?demo) also offers standard sizes and a sample */
function sampleSizeField() {
  const v = question('variant'), generic = S.rec.product.generic, box = S.sizeOf === 'box', state = sizeState();
  const picked = id => S.answers.variant === id && state === (generic ? 'unsure' : 'picked');
  const chips = (act, list) => `<div class="seg">${list.map(o => press(act, o.id, picked(o.id), esc(o.label))).join('')}</div>`;
  const typed = `<div class="dims">${['Length', 'Width', 'Height'].map((n, i) => `<input id="q-size${i}" data-typed="${i}" type="number" inputmode="decimal" min="1" max="100" step="0.1" placeholder="${n}" aria-label="${n} in cm" value="${esc(S.typed[i])}" enterkeyhint="done">`).join('')}</div>`;
  const title = box ? 'Box size inside, cm' : generic ? 'Size of one item, cm' : esc(v.label);
  return block(title, `${!box && !generic ? `${chips('pickSize', v.options)}<span class="small muted">Or the exact size of one, cm</span>` : ''}
    ${typed}
    ${!box && generic && v ? `<span class="small muted">Not sure? Roughly, for a preview</span>${chips('roughSize', v.options)}` : ''}
    <div class="seg">${press('sizeMode', 'sample', state === 'sample', 'I’ll send a sample')}
      ${generic || box ? '' : press('sizeMode', 'unsure', state === 'unsure', 'Not sure')}
      ${press('sizeOf', box ? 'item' : 'box', false, box ? 'Give the item’s size instead' : 'I know the box size', 'link')}</div>`);
}
const boxesField = () => `<label class="${S.f.quantity ? '' : 'guess'}"><span>Boxes</span><input id="q-quantity" data-num="quantity" type="number" inputmode="numeric" min="50" step="50" value="${qty()}"></label>`;
/* what every buyer knows, asked right with the makers */
/* the sample factories ship anywhere, so they ask where and by when; the real makers are all in Bengaluru */
const orderInputs = (boxes = boxesField()) => !DEMO ? (boxes && `<div class="inputs">${boxes}</div>`) : `<div class="inputs">${boxes}
    <label class="${S.cityGiven ? '' : 'guess'}"><span>Deliver to</span><select id="q-city" data-city>${cityOptions()}</select></label>
    <label><span>Needed within</span><select id="q-days" data-days>${[...new Set([0, 10, 15, 30, S.days])].sort((a, b) => a - b).map(v => `<option value="${v}" ${S.days === v ? 'selected' : ''}>${v ? `${v} days` : 'Flexible'}</option>`).join('')}</select></label></div>`;
const howMany = () => block('How many boxes?', `<div class="seg">${[250, 500, 1000, 2000, 5000].map(v => press('need', `quantity:${v}`, S.f.quantity === v, fmt(v))).join('')}<input class="qty" id="q-quantity" data-num="quantity" type="number" inputmode="numeric" min="50" step="50" placeholder="Other" aria-label="Number of boxes" value="${S.f.quantity || ''}"></div>`);
/* the answers it rests on, still editable; amber is our estimate */
function inputs() {
  const r = S.rec, state = sizeState(), v = question('variant');
  const options = (list, current) => list.map(o => `<option value="${o.id}" ${String(current) === String(o.id) ? 'selected' : ''}>${esc(o.label)}</option>`).join('');
  const select = (id, label, list, current, known) => `<label class="${known ? '' : 'guess'}"><span>${esc(label)}</span><select id="q-${id}" data-q="${id}">${options(list, current)}</select></label>`;
  const fixed = (label, text) => `<div class="fixed"><span>${label}</span><output>${esc(text)}</output>${press('resize', '', false, 'Change', 'link')}</div>`;
  const size = state === 'typed' ? (S.f.inner_dims ? '' : fixed(DEMO ? 'Item size' : 'Product size', sized(S.answers.my_dims)))    // box size is the Inside line
    : state === 'sample' ? ''
    : v ? select('variant', v.label, v.options, v.value, state === 'picked') : '';
  const count = question('count');
  if (!DEMO) {
    const weight = S.answers.weight || question('weight')?.value, box = html => html ? `<div class="inputs">${html}</div>` : '';
    return {
      use: box(select('usage', 'Used for', asChoices(USED), val('usage') || r.usage, S.f.usage)
        + select('weight', 'Packed weight', asChoices(E.weight_band), weight, S.answers.weight)),
      look: S.f.print_look ? box(select('print_look', 'Print', asChoices(PRINTS), look_(), true))
        : block('How should it be printed?', `<div class="seg">${asChoices(PRINTS).map(o => press('need', `print_look:${o.id}`, false, o.label)).join('')}</div>`),
      size: box(state === 'typed' ? size : ''),
      count: S.phase === 'results' ? '' : S.f.quantity ? box(boxesField()) : howMany(),
    };
  }
  return `<div class="inputs">${size}
    ${count ? select('count', count.label, count.options, count.value, count.own) : ''}
    ${select('usage', 'Travels', asChoices(USAGE), val('usage') || r.usage, S.f.usage)}
    ${select('print_look', 'Print', asChoices(PRINTS), look_(), S.f.print_look)}
    ${S.phase === 'results' ? '' : boxesField()}
    ${r.questions.filter(q => q.key === 'fragility' || q.key === 'weight').map(q => select(q.key, q.label, q.options, q.value, q.own)).join('')}
  </div>`;
}
const fluted = () => material() === 'corrugated' || (material() === 'carton' && !!recOf()?.strength);
function pickList(k, list, label, current = val(k), name = k) {
  return `<select id="f-${k}" data-field="${k}" aria-label="${name}">${list.map(v => `<option value="${v}" ${String(current) === String(v) ? 'selected' : ''}>${esc(label(v))}</option>`).join('')}</select>`;
}
const field = (label, input) => `<label class="f"><span>${label}</span>${input}</label>`;      // every choice says what it is
const choose = (k, unset, name) => pickList(k, Object.keys(E[k]), v => E[k][v], val(k) || unset, name);
const LAMINATED = ['matte_lam', 'gloss_lam', 'soft_touch', 'thermal', 'pet_lam'];
/* the value of each line, changed where you read it */
/* Board colour is one choice: white-top, or kraft in the shade it comes in */
function boardColour(o) {
  const shades = Object.keys(E.kraft_shade || {}), now = (val('board_colour') || 'kraft') === 'kraft' ? val('kraft_shade') || 'natural' : val('board_colour');
  const list = o.board_colour.flatMap(c => c !== 'kraft' || !shades.length ? [[c, E.board_colour[c]]]
    : shades.map(k => [k, k === 'natural' ? 'Kraft · natural brown' : `Kraft · ${E.kraft_shade[k].toLowerCase()}`]));
  return `<select id="f-shade" data-shade aria-label="Board colour">${list.map(([v, l]) => `<option value="${v}" ${now === v ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>`;
}
/* the papers, layer by layer: our recommendation until they type over one, then theirs. No grade to pick first. */
const layered = () => !DEMO && !!recOf()?.layers?.length;
const paperNow = () => val('strength') === OWN_PAPERS && val('custom_grade')
  || Object.fromEntries((recOf()?.layers || []).map(l => [l.key, [l.gsm, l.bf]]));
function layerFields() {
  const cg = paperNow();
  return `<div class="layers">${recOf().layers.filter(l => !l.hidden && cg[l.key]).map(l => `<div class="layer"><span>${esc(l.label)}</span>
    ${['GSM', 'BF'].map((unit, i) => `<input id="f-layer-${l.key}-${i}" data-layer="${l.key}:${i}" type="number" inputmode="decimal" min="${LAYER_RANGE[i][0]}" max="${LAYER_RANGE[i][1]}" aria-label="${l.label} ${unit}" value="${UI.layers?.[`${l.key}:${i}`] ?? cg[l.key][i]}" enterkeyhint="done"><small>${unit}</small>`).join('')}</div>`).join('')}</div>`;
}
function applyLayers() {
  const draft = UI.layers, cg = structuredClone(paperNow()), before = JSON.stringify(cg);
  UI.layers = null;
  let held = false;
  for (const [at, typed] of Object.entries(draft || {})) {
    const [key, i] = at.split(':'), [lo, hi] = LAYER_RANGE[+i], n = parseFloat(typed);
    if (!cg[key] || !Number.isFinite(n)) continue;
    cg[key][+i] = Math.min(hi, Math.max(lo, n));
    if (cg[key][+i] !== n) held = true;
  }
  if (held) toast('GSM goes from 60 to 500 and BF from 10 to 45');
  if (JSON.stringify(cg) === before) return render();
  Object.assign(S.f, { ply: +(val('ply') || 3), strength: OWN_PAPERS });
  setField('custom_grade', cg);
}
/* the papers, or a burst strength of their own, as Quote Studio takes it */
function paperFields(o) {
  const now = String(val('strength') || 'standard'), own = now.match(/^bs_(\d+)(?:_(\d))?$/);
  if (DEMO) return field('Paper', pickList('strength', o.strength, v => E.strength[v].split(' (')[0], now, 'Paper'));
  return (layered() ? `<div class="f paper"><span>Paper (GSM)</span>${layerFields()}</div>` : '') + field('Or burst strength (BS)',
    `<input class="qty" id="f-bs" data-bs type="number" inputmode="decimal" min="3" max="40" step="0.5" placeholder="e.g. 12" value="${own ? +`${own[1]}.${own[2] || 0}` : ''}" enterkeyhint="done">`);
}
function control(key) {
  const mat = material(), o = options.materials[mat];
  if (key === 'inner_dims') return `<div class="size">${['Length', 'Width', 'Height'].map((n, i) => `<input id="e-size${i}" data-draft="${i}" type="number" inputmode="decimal" min="0" step="any" value="${esc(UI.draft?.[i] ?? +(dims()[i] / UNITS[S.unit]).toFixed(2))}" enterkeyhint="done" aria-label="${n} inside, ${S.unit}">`).join('<span>×</span>')}${DEMO ? '<span>cm</span>' : unitPick()}</div>`;
  if (key === 'material') return pickList('material', S.rec.materials.map(m => m.value), v => E.material[v], mat, 'Material')
    + (mat === 'carton' && o.backing.length > 1 ? pickList('backing', o.backing, v => E.backing[v], val('backing'), 'Backing') : '')
    + (!DEMO ? '' : mat === 'rigid' ? pickList('wrap', o.wrap, v => E.wrap[v], val('wrap'), 'Wrap') + pickList('closure', o.closure, v => E.closure[v], val('closure'), 'Closure')
      : fluted() ? pickList('board_colour', o.board_colour, v => E.board_colour[v], val('board_colour') || 'kraft', 'Board colour') : '');
  if (key === 'board') {
    if (mat === 'rigid') return field('Greyboard', pickList('greyboard_mm', o.greyboard_mm, v => `${v} mm`, val('greyboard_mm'), 'Greyboard'))
      + (DEMO ? '' : field('Wrap', pickList('wrap', o.wrap, v => E.wrap[v], val('wrap'), 'Wrap')) + field('Inside', choose('inside_wrap', 'none', 'Inside'))
        + field('Closure', pickList('closure', o.closure, v => E.closure[v], val('closure'), 'Closure'))
        + field('Insert', pickList('insert', ['none', ...o.inserts.filter(x => x !== 'none')], v => v === 'none' ? 'No insert' : E.insert[v], val('insert') || 'none', 'Insert')));
    if (!fluted()) {
      const board = val('carton_board') || Object.keys(o.carton_boards)[0];
      return field('Card', pickList('carton_board', Object.keys(o.carton_boards), v => E.carton_board[v], board, 'Board'))
        + field('GSM', pickList('carton_gsm', o.carton_boards[board] || [], v => `${v} GSM`, val('carton_gsm'), 'Weight of card'));
    }
    const ply = +(val('ply') || 3);
    const flute = field('Flute', pickList('flute', o.flute.filter(x => (x.length === 1 ? 3 : x.length === 2 ? 5 : 7) === ply), v => `${v}-flute`, val('flute'), 'Flute'));
    const layers = field('Ply', pickList('ply', o.ply, v => `${v}-ply`, ply, 'Ply'));
    return layers + (DEMO ? flute + paperFields(o) : paperFields(o) + field('Colour', boardColour(o)) + flute);
  }
  if (key === 'insert') return pickList('insert', ['none', ...o.inserts.filter(x => x !== 'none')], v => v === 'none' ? 'Nothing' : E.insert[v], val('insert') || 'none', 'Insert');
  return (DEMO ? field('Method', pickList('print_method', o.prints.filter(x => x !== 'none'), v => E.print_method[v].split(',')[0], val('print_method'), 'Printing method')) : '')
    + (DEMO ? '' : press('pantone', '', !!val('pantone'), 'Exact brand colour', 'btn ghost sm'))
    + (look_() === 'logo' ? field('Logo colours', pickList('print_colours', [1, 2], v => `${v} colour${v > 1 ? 's' : ''}`, val('print_colours') || 1, 'Logo colours')) : '')
    + field('Sides', pickList('print_sides', Object.keys(E.print_sides), v => E.print_sides[v], val('print_sides') || 'outside', 'Sides printed'));
}
/* how it looks is theirs: never recommended */
function lookRows() {
  const chip = (k, v, label) => press('toggle', `${k}:${v}`, (val(k) || []).includes(v), label);
  const noPrintLine = !S.rec.parts.some(p => p.key === 'print_method');
  return `<div><dt>Finish</dt><dd>${pickList('finish', options.finishes, v => v === 'none' ? 'No finish' : E.finish[v], val('finish') || 'none', 'Finish')}${!DEMO && material() === 'carton' && LAMINATED.includes(val('finish')) ? choose('lam_sides', 'outside', 'Lamination sides') : ''}
      ${cost('finish', ...(noPrintLine ? ['print_method'] : []))}</dd></div>
    <div><dt>Add-ons</dt><dd><div class="seg">${options.extras.map(v => chip('extras', v, EXTRAS[v])).join('')}${Object.keys(FEATURES).map(v => chip('features', v, FEATURES[v])).join('')}</div>${cost('extras', 'features')}</dd></div>`;
}
const factories = n => n ? `${n} factor${n > 1 ? 'ies' : 'y'}` : 'No factory';
const made = () => S.rec.makers.filter(q => q.can).length;
/* a choice of theirs that cuts the factories says so where it was made */
function cost(...at) {
  return (S.rec.limits || []).filter(l => at.includes(l.line) && l.line !== 'quantity')
    .map(l => `<small class="warn">${factories(made())} with ${esc(l.what)}, ${l.can} without</small>`).join('');
}
/* one tap to undo whatever is in the way */
const fixes = () => (S.rec.limits || []).map((l, i) => btn('fixLimit',
  l.line === 'quantity' ? `Make it ${l.what}: ${factories(l.can)}` : l.line === 'design' ? `Change design: ${factories(l.can)}` : `Without ${l.what}: ${factories(l.can)}`,
  'ghost sm', i)).join('');
function namedMethod(editable) {
  const named = S.f.print_method && E.print_method[S.f.print_method].split(',')[0];
  return named ? `<small class="yours">${esc(named)}, as you asked</small>${editable ? press('dropMethod', '', false, 'Remove', 'link') : ''}` : '';
}
function printRow(editable) {
  return `<div><dt>Printing</dt><dd>${editable ? `<div class="values">${control('print_method')}</div>` : `<b>${esc(PRINTS[look_()] + inkLines(val))}</b>`}
    ${namedMethod(editable)}${editable ? cost('print_method') : ''}</dd></div>`;
}
function lines(editable, only = null, looks = editable) {
  const note = p => p.key !== 'inner_dims' || sizeState() === 'picked' || sizeState() === 'typed' ? null
    : sizeState() === 'sample' ? 'from your sample' : 'typical size, not confirmed';
  const parts = S.rec.parts.filter(p => (DEMO || p.key !== 'insert') && (!only || only.includes(p.key)));
  if (!parts.length && !looks) return '';
  return `<dl class="picks">${parts.map(p => {
    if (!DEMO && p.key === 'print_method') return printRow(editable);
    const tag = note(p) ? `<small class="warn">${note(p)}</small>` : p.yours ? '<small class="yours">your choice</small>' : '';
    return `<div><dt>${p.label}</dt><dd>${editable ? `<div class="values">${control(p.key)}</div>` : `<b>${esc(p.value)}</b>`}
      ${p.spec && !(editable && p.key === 'board' && layered()) ? `<span class="spec">${esc(p.spec)}</span>` : ''}${p.why ? `<p>${esc(p.why)}</p>` : ''}${tag}
      ${p.ours ? `<p class="ours">My pick: ${esc(p.ours)}</p>` : ''}${p.warn ? `<small class="warn">${esc(p.warn)}</small>` : ''}${editable ? cost(p.key) : ''}
      ${p.yours && editable && (p.key !== 'inner_dims' || p.ours) ? press('useOurs', p.key, false, 'Use my pick', 'link') : ''}</dd></div>`;
  }).join('')}${looks ? lookRows() : ''}</dl>`;
}
/* calculated load it takes against load it gets; fluted boards only */
function strength() {
  const s = S.rec.strength;
  if (!s) return '';
  return `<div class="strength"><div class="sub-h">Will it hold?</div>
    <dl>${s.rows.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>
    ${s.enough ? '' : '<p class="small warn-line">Not enough for this stack. Pick a stronger board.</p>'}
    <p>${esc(s.test)}</p>
    <details data-k="basis"><summary>How this is worked out</summary><p>${esc(s.basis)}</p><p>GSM is paper weight per m². BF is burst factor, the paper’s strength.</p></details></div>`;
}
function designPick(between = '') {
  // marked only where the design itself is what narrows it
  const rare = code => { const n = S.rec.scarce?.[code]; return n === undefined || (n === 1 && made() < 2) ? '' : `<small>${factories(n)}</small>`; };
  if (hasDesign() && !UI.picking) return `<div class="sub-h">Your design</div><div class="chosen"><span class="thumb" data-thumb="${val('design')}"></span><b>${esc(design().name)}</b>${press('redesign', '', false, 'Change', 'link')}</div>${cost('design')}${between}`;
  const chips = CHIPS.filter(([k]) => offered(k).length);
  const tab = chips.some(([k]) => k === UI.family) ? UI.family : 'suits';
  const all = tab === 'suits' ? S.rec.designs : offered(tab).filter(d => !S.rec.undrawable?.includes(d.code));
  const list = tab === 'suits' && !UI.allDesigns ? all.slice(0, 8) : all;
  const cards = `<div class="alts">${list.map(d => `<button type="button" data-act="design" data-v="${d.code}" aria-pressed="${S.f.design === d.code}"><span class="thumb" data-thumb="${d.code}"></span><b>${esc(d.name)}</b>${rare(d.code)}</button>`).join('')}</div>
    ${all.length ? '' : `<p class="small muted">None of these can be made at ${sized(dims())}.</p>`}
    ${tab === 'suits' && all.length > 8 ? press('allDesigns', '', UI.allDesigns, UI.allDesigns ? 'Show fewer' : `Show all ${all.length}`, 'link') : ''}`;
  return `<div class="sub-h">${hasDesign() ? 'Your design' : 'Your design: pick one'}</div>
    <div class="seg">${press('family', 'suits', tab === 'suits', 'Suits your box')}${chips.map(([k, label]) => press('family', k, tab === k, label)).join('')}</div>
    ${tab === 'suits' ? between + cards : cards + between}`;
}
/* two parts, so nothing they fill in reads as my advice: what I recommend (material and board, with why), then
   what only they can say, in the order Quote Studio's brand page asks it */
function ordered(confirmSize) {
  const at = inputs();
  return `${S.phase === 'results' ? '<div class="card-h"><b>My recommendation</b></div>' : ''}
    ${lines(true, ['material', 'board'], false)}
    ${sizeOk() ? strength() : ''}
    ${S.rec.note ? `<p class="small warn-line">${esc(S.rec.note)}</p>` : ''}
    <div class="card-h theirs"><b>Your choices</b></div>
    ${designPick(at.use)}
    ${at.look}${S.f.print_look ? lines(true, ['print_method']) : lines(true, [], true)}
    ${at.size}${confirmSize}${sizeOk() ? lines(true, ['inner_dims'], false) : ''}
    ${at.count}`;
}
/* makers show as soon as there's a design, a size, a print and how many, and go if any is lost */
function settle() {
  const ready = hasDesign() && sizeOk() && (DEMO || !!(S.f.print_look && S.f.quantity));
  if (S.phase === 'rec' && ready) { S.phase = 'results'; S.unpicked = []; put('results'); }
  else if (S.phase === 'results' && !ready) { S.phase = 'rec'; S.thread = S.thread.filter(e => e.t !== 'results'); }
}
const cityOptions = () => `${S.cityGiven ? '' : '<option value="">Choose city</option>'}${CITIES.map(c => `<option ${S.cityGiven && S.city === c ? 'selected' : ''}>${c}</option>`).join('')}`;
function recTitle() {
  return S.rec ? `${hasDesign() ? `${design().name} · ` : ''}${part('material')?.value || ''} · ${part('board')?.value || ''}` : 'Your box';
}

const trace = () => `<ol class="trace">${STEPS.map((t, i) => `<li style="animation-delay:${i * STEP_MS - (STEPS.length * STEP_MS - working())}ms"><b>${t}</b></li>`).join('')}</ol>`;
const CARDS = {
  own: () => `${ownCard()}${!S.own.busy && ownReady() ? realMakers() : ''}`,
  browse: browseCard,

  need() {
    if (!S.rec) return `<div class="card"><p class="thinking">Reading that…</p></div>`;
    const count = question('count'), miss = missing();
    const chips = (key, list, current) => `<div class="seg">${list.map(o => press('need', `${key}:${o.id}`, String(current) === String(o.id), esc(o.label))).join('')}</div>`;
    const ask = {
      size: sizeField,
      quantity: howMany,
      print_look: () => block('How should it be printed?', chips('print_look', asChoices(PRINTS), S.f.print_look)),
      usage: () => block('Used for', chips('usage', asChoices(USED), S.f.usage)),
      weight: () => block('Packed weight', chips('weight', asChoices(E.weight_band), S.answers.weight)),
    };
    const show = Object.keys(NEEDS).filter(k => S.asked?.includes(k) || miss.includes(k));
    return `<div class="card need"><div class="card-h"><b>Before I recommend</b></div>
      ${closeChips()}
      ${show.map(k => ask[k]()).join('')}
      ${DEMO ? '' : press('skipNeed', '', false, 'Not sure, skip', 'link')}</div>`;
  },

  rec() {
    if (!['rec', 'results'].includes(S.phase)) return `<details class="done" data-k="rec"><summary>✓ ${esc(recTitle())}</summary><div>${S.rec ? lines(false) : ''}</div></details>`;
    if (!S.rec) return `<div class="card"><p class="muted">Working out your box…</p></div>`;
    const r = S.rec;
    const folded = S.phase === 'results';
    const head = folded ? `<summary><b>Your box details</b><span>${esc(recTitle())} · ${sized(dims())}</span><span>Check or change. Not sure? Leave them as they are.</span></summary>`
      : '<div class="card-h"><b>My recommendation</b></div>';
    const confirmSize = sizeOk() ? '' : `<div class="confirm-size"><p>${DEMO ? 'This is a typical size. Confirm it, or send a sample, before I ask any maker.' : 'Enter your size to see makers.'}</p>${sizeField()}</div>`;
    const wrap = body => `<${folded ? 'details data-k="box"' : 'div'} class="card rec ${busy ? 'busy' : ''}">${head}
      ${closeChips()}
      ${body}</${folded ? 'details' : 'div'}>`;
    if (!DEMO) return wrap(ordered(confirmSize));
    return wrap(`${hasDesign() ? '' : designPick()}
      ${inputs()}
      ${confirmSize}
      ${lines(true)}
      ${r.note ? `<p class="small warn-line">${esc(r.note)}</p>` : ''}
      ${strength()}
      ${hasDesign() ? designPick() : ''}`);
  },

  results() {
    if (S.phase !== 'results') return '';
    if (!S.rec) return `<div class="card"><p class="muted">Working out your box…</p></div>`;
    if (!DEMO) return realMakers();
    const { shown, out, can } = match();
    if (!shown.length) return S.repeat ? cantRepeat(out) : nobody(out);
    const when = orderInputs();
    const head = S.repeat ? 'Your factory' : `${can} of ${S.rec.makers.length} factories can make it`;
    const few = !S.repeat && can === 1 && fixes() ? `<div class="acts few">${fixes()}${S.days ? btn('fixDate', 'Drop the deadline', 'ghost sm') : ''}</div>` : '';
    if (!S.cityGiven) return `<div class="card results ${busy ? 'busy' : ''}"><div class="card-h"><b>${head}</b></div>${few}${when}<p class="small muted">Choose a city to see ${can > 1 ? 'them' : 'it'}.</p></div>`;
    const sameBoard = shown.every(q => boardText(q) === boardText(shown[0])), tag = tags(shown);
    return `<div class="card results ${busy ? 'busy' : ''}"><div class="card-h"><b>${head}</b>${!S.repeat && can > shown.length ? `<span>${shown.length} shown, by run size and date</span>` : ''}</div>
      ${few}${when}
      ${shown.map(q => `<label class="mk"><input type="checkbox" data-pick="${q.id}" ${S.unpicked.includes(q.id) ? '' : 'checked'}>
        <div><b>${esc(q.name)}</b>${tag[q.id] ? `<em class="best">${esc(tag[q.id])}</em>` : ''}<span class="sub">${esc(q.area || q.city)}${sameBoard ? '' : ` · ${esc(boardText(q))}`}</span></div>
        <dl><div><dt>In hand, about</dt><dd>${day(inHand(q))}</dd></div><div><dt>Making</dt><dd>${q.lead_days} days</dd></div>${q.years ? `<div><dt>In business</dt><dd>${esc(q.years)}</dd></div>` : ''}</dl></label>`).join('')}
      ${out.length ? `<details class="why-not" data-k="whynot"><summary>${out.length} not shown</summary><p class="small muted">${out.map(([q, why]) => `<b>${esc(q.name)}</b>: ${esc(why)}`).join('<br>')}</p></details>` : ''}
      ${sendForm()}</div>`;
  },

  quotes() {
    if (S.phase === 'order') return '';
    const replied = S.asks.filter(a => a.status !== 'asked').length;
    const spare = match().ranked.find(q => !S.asks.some(a => a.id === q.id));
    const waiting = replied < S.asks.length, any = S.asks.some(a => a.status === 'confirmed' || a.status === 'changed');
    return `<div class="card"><div class="card-h"><b>Requests</b><span>${replied} of ${S.asks.length} replied</span></div>
      <div>${S.asks.map(a => {
        const [cls, label, next] = a.status === 'asked' ? ['', 'Asked', '']
          : a.status === 'confirmed' ? ['good', 'Can make it', `In hand about ${day(inHand(a.q))}`]
          : a.status === 'changed' ? ['warn', 'Suggests a change', 'A heavier paper grade']
          : ['bad', 'Declined', 'No capacity right now'];
        const action = a.status === 'confirmed' || a.status === 'changed' ? btn('choose', 'Choose', 'sm', a.id)
          : a.status === 'declined' && spare ? btn('askSpare', `Ask ${esc(spare.name)} instead`, 'ghost sm', spare.id) : '';
        return `<div class="qrow"><div><b>${esc(a.q.name)}</b><span class="pill ${cls}">${label}</span></div><span></span>
          ${next || action ? `<div class="foot"><span class="next">${next}</span>${action}</div>` : ''}</div>`;
      }).join('')}</div>
      <p class="small muted">${waiting ? 'A maker silent for 6 hours counts as a no.' : any ? 'Choose one. I’ll tell the others no.' : 'No one can take it. Change something and I’ll ask again.'}</p>
      ${waiting ? `<div class="demo"><span>Prototype: the makers haven’t replied.</span><span>${btn('simulate', 'Reply for them', 'sm')} ${btn('factory', 'Factory view', 'ghost sm')}</span></div>` : ''}</div>`;
  },

  order() {
    const at = AT[S.stage], a = chosenAsk();
    const done = [S.sampled ? 'Sample approved' : 'Skipped', look_() === 'none' ? 'Not needed' : 'Approved', 'Confirmed', 'Made and dispatched', 'Received'];
    return `<div class="card"><div class="card-h"><b>Your order</b><span>${fmt(qty())} boxes · ${esc(a.q.name)}</span></div>
      <ol class="track">${ORDER_STAGES.map((t, i) => `<li class="${i < at ? 'ok' : i === at ? 'now' : 'wait'}" ${i === at ? 'aria-current="step"' : ''}>
        <b>${t}</b>${i < at ? `<div class="small muted">${done[i]}</div>` : i === at ? `<div class="now-box">${orderStep()}</div>` : ''}</li>`).join('')}</ol></div>`;
  },
};

/* the real makers: nothing is sent from here, each message goes from their own WhatsApp */
function search() {
  if (S.phase === 'browse') return kindSearch(S.kind);
  if (S.phase === 'own') return ownSearch();
  const sp = spec(), extras = [...(val('extras') || []), ...(val('features') || [])], fluted = !!S.rec.strength;   // only fluted boxes have a strength figure
  const types = typesFor({ family: design().family, code: val('design'), material: val('material') || sp.material, fluted });
  return { types, qty: qty(), print: look_() === 'none' ? null : val('print_method') || sp.print_method,
    finishes: [val('finish'), ...extras].filter(f => f && f !== 'none'), ply: fluted ? +(val('ply') || sp.ply) : 0,
    need: S.days || Infinity, travel: transit(S.city) };
}
function message(m, q, linked) {
  if (S.phase === 'browse') return kindMessage(m);
  if (S.phase === 'own') return ownMessage(m, q, linked);
  const sp = spec(), [one] = TYPE_WORDS[q.types[0]];
  const rigid = (val('material') || sp.material) === 'rigid';
  const chosen = ['material', 'board', ...(DEMO ? ['insert'] : [])].map(part).filter(p => p && p.value)
    .map(p => `• ${p.label}: ${p.value}${p.spec ? ` · ${p.spec}` : ''}`);
  // a rigid box's holder is part of our pick; elsewhere only one they asked for
  const also = extraLines(rigid, k => k === 'insert' && !rigid ? S.f.insert : val(k));
  return [`Hi ${m.name} team, I found you on ${PAGE}`, 'I’d like a quote for custom boxes:',
    `• Box: ${design().name}${design().name.toLowerCase() === one.toLowerCase() ? '' : ` (${one})`}`, `• Quantity: ${fmt(q.qty)}`,
    ...(S.f.usage ? [`• Used for: ${USED[S.f.usage] || S.f.usage}`] : []),
    ...(S.answers.weight ? [`• Packed weight: ${E.weight_band[S.answers.weight]}`] : []),
    ...(S.answers.my_dims ? [`• Product size: ${sized(S.answers.my_dims)}`] : []),
    `• Inside size: ${sized(dims())}${sizeState() === 'sample' ? ' (I’ll send one item to measure)' : ''}`,
    ...chosen, ...also, `• Printing: ${PRINTS[S.f.print_look || look_()]}${S.f.print_method && look_() !== 'none' ? ` (${E.print_method[S.f.print_method].split(',')[0].toLowerCase()})` : ''}${inkLines(val)}`,
    ...(q.finishes.length ? [`• Finish: ${q.finishes.map(f => E.finish[f] || EXTRAS[f] || FEATURES[f] || f).join(', ')}`] : []),
    `• Deliver to: ${S.city}${S.days ? `, within ${S.days} days` : ''}`,
    'Please share your rate per box, any die charge, your minimum order and lead time.'].join('\n');
}
const about = f => f.stated ? fmt(f.v) : `~${fmt(f.v)} est.`;
const days = l => {
  const a = l?.lo ?? l?.hi, b = l?.hi ?? l?.lo;
  return a == null ? 'Ask' : `${a === b ? a : `${a}–${b}`} days${l.stated ? '' : ' est.'}`;
};
/* what the maker's page holds: the message's own lines, what they typed, the drawing's spec and their files */
function boxShare(m, q) {
  const rows = message(m, q).split('\n').filter(l => l.startsWith('• ') && l.includes(': '))
    .map(l => [l.slice(2, l.indexOf(': ')), l.slice(l.indexOf(': ') + 2)]);
  const words = S.thread.filter(e => e.t === 'you').map(e => e.text);
  const die = S.phase !== 'own' && sizeOk() ? { ...spec(), inner_dims: dims() } : undefined;
  const files = S.phase === 'own' ? ownFiles.get(S.own.id) || [] : [];
  return { key: JSON.stringify([rows, words, die, S.phase === 'own' && S.own.id]), details: { rows, words, spec: die }, files };
}
/* the WhatsApp message, written now and finished once the link is known: what's typed meanwhile isn't part of it */
function writer(m, q, box) {
  const whole = message(m, q, true) + quoteLine(m, q), partly = message(m, q) + quoteLine(m, q);
  return link => {
    const files = box.files.length, all = link && files && !link.missed;
    const label = all ? 'All my details and files' : box.details.spec ? 'All my details and dieline' : 'All my details';
    const text = `${all ? whole : partly}${link ? `\n\n${label}: ${link.url}` : ''}`;
    return `https://wa.me/91${m.whatsapp}?text=${encodeURIComponent(text)}`;
  };
}
const sending = new Set();
/* the tap on WhatsApp: the link is made now, so nothing of theirs is stored until they send */
function sendBox(e, a, m, q) {
  const box = boxShare(m, q), write = writer(m, q, box), done = shared(box.key);
  if (done || a.dataset.plain) { a.href = write(done); return; }
  e.preventDefault();
  if (sending.has(box.key)) return;
  sending.add(box.key);
  // with no files the link takes a moment: a tab opened now cannot be blocked. Files take longer, and a phone would
  // pause this page behind a new tab, so they are added here first
  const tab = box.files.length ? null : window.open('', '_blank');
  if (tab) { tab.opener = null; tab.document.title = 'WhatsApp'; tab.document.body.textContent = 'Adding your box details…'; }
  const face = a.innerHTML;
  if (!tab) a.textContent = 'Adding your files…';
  share(box.key, box.details, box.files).then(link => ({ link }), () => ({ link: null })).then(({ link }) => {
    sending.delete(box.key);
    a.innerHTML = face;
    const url = write(link);
    if (!link) a.dataset.plain = '1';                     // the next tap sends the message as it is
    if (tab) return tab.location.replace(url);
    const win = window.open(url, '_blank');
    if (win) win.opener = null;
    else toast(link ? 'Ready. Tap WhatsApp again' : 'Couldn’t add your details. Tap again to send without them');
    if (win && link?.missed) toast('Some files didn’t fit the link. Send them in the chat');
  });
}
/* one card a maker, laid out like a supplier directory: who, three facts to compare, what they make. Only what the
   list holds: a figure we worked out says "est.", and one nobody stated says "Ask". */
const initials = n => n.replace(/\(.*?\)/g, '').split(/\s+/).filter(w => /^[a-z0-9]/i.test(w)).slice(0, 2).map(w => w[0].toUpperCase()).join('');
const MAKES = t => { const w = TYPE_WORDS[t]?.[1] || `${t.replace(/_/g, ' ')}${t.endsWith('s') ? '' : 's'}`; return `${w[0].toUpperCase()}${w.slice(1)}`; };
const SHOWN = 3;                                                     // box types named on a card
/* the WhatsApp mark: a speech bubble with a handset in it */
const WA_ICON = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" d="M21 11.5a8.4 8.4 0 0 1-12.3 7.400L3 21l2.100-5.700A8.400 8.400 0 1 1 21 11.500z"/><path fill="currentColor" transform="translate(7.300 6.300) scale(.42)" d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.700c.1 1 .4 1.900.7 2.800a2 2 0 0 1-.5 2.100L8.100 9.900a16 16 0 0 0 6 6l1.300-1.300a2 2 0 0 1 2.100-.400c.9.300 1.800.600 2.800.700a2 2 0 0 1 1.700 2z"/></svg>';
const contactTag = (m, how) => `data-contact="${how}" data-maker="${m.id}" target="_blank" rel="noopener"`;
const contactLink = (m, q) => m.whatsapp ? `<a class="btn sm wa" ${contactTag(m, 'whatsapp')} href="https://wa.me/91${m.whatsapp}?text=${encodeURIComponent(message(m, q) + quoteLine(m, q))}">${WA_ICON}WhatsApp</a>`
  : m.phone ? `<a class="btn sm" ${contactTag(m, 'call')} href="tel:${esc(m.phone.replace(/[^\d+]/g, ''))}">Call</a>` : '';
const portfolioLink = m => m.portfolio ? `<a class="btn sm ghost" ${contactTag(m, 'portfolio')} href="${esc(m.portfolio)}">Portfolio ↗</a>` : '';
const nameLink = m => m.website ? `<a ${contactTag(m, 'website')} href="${esc(m.website)}">${esc(m.name)}</a>` : esc(m.name);
const shotsOf = m => m.photos ? `<div class="shots">${m.photos.map(p => `<a href="${esc(p.url)}" target="_blank" rel="noopener" title="${esc(p.shows)}${p.by ? ` · Photo: ${esc(p.by)}, Google Maps` : ''}"><img src="${esc(p.url)}" alt="${esc(p.shows)}" loading="lazy" referrerpolicy="no-referrer"></a>`).join('')}</div>` : '';
/* what is known of them; what isn't is left off */
function facts(m, moq, p) {
  const stat = (label, value, note = '') => `<div><dt>${label}</dt><dd>${value}${note ? ` <i>${note}</i>` : ''}</dd></div>`;
  const lead = p?.lead_days ? `${Math.ceil(p.lead_days)} days` : days(m.lead);
  return `<dl class="facts">${m.rating ? stat('Google rating', m.rating, `/5 (${fmt(m.reviews)})`) : ''}
    ${moq ? stat('Min order', fmt(moq.v), moq.stated ? '' : 'est.') : ''}
    ${lead === 'Ask' ? '' : stat('Lead time', lead.replace(' est.', ''), p?.lead_days || m.lead.stated ? '' : 'est.')}</dl>`;
}
const whoHead = m => `<header><span class="logo" aria-hidden="true">${esc(initials(m.name))}</span><div><b>${nameLink(m)}</b>
    <span class="sub">${esc(m.area)}${m.since ? ` · Since ${m.since}` : ''}</span></div></header>`;
const offers = m => [m.design && '✓ Design help', m.samples && '✓ Samples', m.delivery && '✓ Delivery'].filter(Boolean).join(' &nbsp; ');
const typesOf = (m, q) => Object.keys(m.types).sort((a, b) => q.types.includes(b) - q.types.includes(a));
const listed = new Map();                                            // what each card was drawn from, for its profile
function makerCard({ m, moq, confirmed }, q, p) {      // p: their instant quote, which settles minimum, days and fit
  if (p) { confirmed = false; if (p.min_qty) moq = { v: p.min_qty, stated: true }; }
  listed.set(m.id, { m, moq, q, p });
  const types = typesOf(m, q);
  return `<li>${whoHead(m)}
    ${shotsOf(m)}
    ${p ? quoteTag(p, q.qty) : ''}
    ${facts(m, moq, p)}
    <span class="cap">${m.known ? 'Known for' : 'Makes'}</span>
    <div class="cats">${m.known ? m.known.map(t => `<span>${esc(t)}</span>`).join('')
      : `${types.slice(0, SHOWN).map(t => `<span>${MAKES(t)}</span>`).join('')}${types.length > SHOWN ? `<span>+${types.length - SHOWN}</span>` : ''}`}</div>
    ${offers(m) ? `<span class="has">${offers(m)}</span>` : ''}
    ${confirmed && S.phase !== 'browse' ? '<em class="best">Fits all they state</em>' : ''}
    ${m.warns.length ? `<small class="warn">Buyer reviews warn: ${esc(m.warns.join(', ').toLowerCase())}</small>` : ''}
    <div class="mk-acts">${btn('profile', 'Profile', 'sm ghost', m.id)}${portfolioLink(m)}${contactLink(m, q)}</div></li>`;
}
/* everything we hold on a maker: what buyers say, their machines, what they print, the brands they name */
function showProfile(id) {
  const { m, moq, q, p } = listed.get(id);
  const rows = [['Known for', m.known?.join(' · ')], ['Makes', typesOf(m, q).map(MAKES).join(', ')],
    ['Praise', m.praise], ['Complaints', m.complaints], ['Buyers warn', m.warns.join(', ')],
    ['Machines', m.machines?.join(' · ')], ['Printing', m.print?.map(x => E.print_method[x]?.split(',')[0] || (x === 'uv' ? 'UV' : x)).join(', ')],
    ['Samples', m.samples], ['Design help', m.design], ['Delivery', m.delivery], ['Certificates', m.certs?.join(', ')],
    ['Brands on their site', m.clients?.join(', ')]].filter(([, v]) => v);
  const box = $('profile');
  box.innerHTML = `<div class="makers"><div class="prof"><button type="button" class="prof-x" data-act="closeProfile" aria-label="Close">✕</button>
    ${whoHead(m)}${shotsOf(m)}${p ? quoteTag(p, q.qty) : ''}${facts(m, moq, p)}
    <dl class="rows">${rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v[0].toUpperCase() + v.slice(1))}</dd></div>`).join('')}</dl>
    ${m.praise || m.complaints ? '<p class="small muted">Praise and complaints are our summary of their Google reviews.</p>' : ''}
    <div class="mk-acts">${m.website ? `<a class="btn sm ghost" ${contactTag(m, 'website')} href="${esc(m.website)}">Website ↗</a>` : ''}${portfolioLink(m)}${contactLink(m, q)}</div></div></div>`;
  box.showModal(); box.scrollTop = 0;
}
const LIST = 20;
function realMakers() {
  const q = search(), price = pricing();
  shown = new Map(price.list.map(p => [p.maker, p]));
  const found = findMakers(q, shown), { hidden } = found, [, many] = TYPE_WORDS[q.types[0]];
  const fits = [...price.list.map(p => found.fits.find(f => f.m.id === p.maker) || { m: maker(p.maker), moq: null, ask: [] }).filter(f => f.m),
    ...found.fits.filter(f => !shown.has(f.m.id))];                 // those who quote it come first, cheapest first
  const why = [[hidden.type, `don’t list ${many}`], [hidden.moq.length, `need more than ${fmt(q.qty)}`], [hidden.late, 'state a longer lead time']]
    .filter(([n]) => n).map(([n, text]) => `${n} ${text}`).join(' · ');
  const least = hidden.moq.length ? Math.min(...hidden.moq) : 0;
  const fix = fits.length > 2 ? '' : `<div class="acts few">${least ? btn('need', `Make it ${fmt(least)}`, 'ghost sm', `quantity:${least}`) : ''}${S.days ? btn('fixDate', 'Drop the deadline', 'ghost sm') : ''}</div>`;
  const head = fits.length ? `AI matched ${fits.length} of ${count()} box makers` : 'No maker on the list fits this';
  const open = `<div class="card results ${busy ? 'busy' : ''}"><div class="card-h"><b>${head}</b>${fits.length > LIST ? `<span>${LIST} shown</span>` : ''}</div>${fix}${orderInputs(S.phase === 'own' ? '' : boxesField())}`;
  if (!S.cityGiven) return `${open}<p class="small muted">${fits.length ? 'Choose a city to see them.' : why}</p></div>`;
  return `${open}
    ${!fits.length && S.days ? `<p class="small muted">${served()}</p>` : ''}
    ${fits.length ? `<p class="small muted">Matched on box type, quantity and print. ${served()} WhatsApp opens with your box written out; you press send${S.phase === 'own' ? ', then attach your files there' : ''}.</p>
      ${price.line ? `<p class="quoting">${price.line}</p>` : ''}
      <ol class="makers">${fits.slice(0, LIST).map(f => makerCard(f, q, shown.get(f.m.id))).join('')}</ol>
      ${S.phase === 'own' ? '' : `<div class="acts">${btn('download', 'Download the dieline to attach', 'ghost sm')}</div>`}` : ''}
    <p class="small muted">${why ? `Not shown: ${why}. ` : ''}<a class="link" target="_blank" rel="noopener" href="${PAGE}?box=${q.types[0]}&qty=${q.qty}">See the full list</a></p></div>`;
}

/* who it's from: sending is the one deliberate tap */
function sendForm() {
  const n = picked().length;
  return `<p class="small muted">They get this box and its dieline${S.logo ? ', with your logo' : ''}. Only the one you choose sees your number.${sizeState() === 'sample' && !S.repeat ? ' Send one item to the maker you choose, so they can measure it.' : ''}</p>
    <div class="two"><div class="field"><label for="name">Your name</label><input id="name" autocomplete="name" value="${esc(S.name || who.name || '')}"></div>
      <div class="field"><label for="phone">WhatsApp number</label><input id="phone" inputmode="tel" autocomplete="tel" placeholder="+91" value="${esc(S.phone || who.phone || '')}"></div></div>
    <div class="acts send-bar">${btn('send', n ? `Send to ${n} maker${n > 1 ? 's' : ''}` : 'Pick a maker', '', '', !n || busy)}</div>`;
}
function nobody(out) {
  const tally = {};
  for (const [q, why] of out) (q.can ? [why] : q.why.map(plainWhy)).forEach(w => { tally[w] = (tally[w] || 0) + 1; });
  const top = Object.entries(tally).sort((a, b) => b[1] - a[1]).slice(0, 3);
  const extra = [...ADVANCED, 'material'].some(k => S.f[k] !== undefined);
  return `<div class="card results"><div class="card-h"><b>Nobody can make exactly this</b></div>
    ${orderInputs()}
    <p>${top.map(([w, n]) => `${esc(w)} <span class="muted">· ${n} factor${n > 1 ? 'ies' : 'y'}</span>`).join('<br>') || 'No factory is available for this box.'}</p>
    <div class="acts">${fixes() || (extra ? btn('fixPicks', 'Use our recommendation', 'ghost') : '')}${S.days ? btn('fixDate', 'Drop the deadline', 'ghost') : ''}</div></div>`;
}
function cantRepeat(out) {
  return `<div class="card results"><div class="card-h"><b>Your factory can’t make this change</b></div>
    ${orderInputs()}
    <p>${out.map(([q, why]) => `${esc(q.name)}: ${esc(why)}`).join('<br>')}</p>
    <div class="acts">${btn('findOthers', 'See other factories')}</div></div>`;
}
const chosenAsk = () => S.asks.find(a => a.id === S.makerId);
function recap(a) {
  const rows = [['In hand, about', day(inHand(a.q))], ['Change', a.status === 'changed' ? 'Heavier paper grade' : '']];
  return `<div class="receipt">${rows.filter(([, v]) => v).map(([k, v]) => `<div><span>${k}</span><span>${esc(v)}</span></div>`).join('')}</div>
    <p class="small muted">${esc(a.q.name)} sends their quote and payment terms to you directly. Confirm once you’re happy with them.</p>`;
}

function orderStep() {
  const a = chosenAsk(), q = a.q;
  const you = '<span class="pill you">Your turn</span>', them = `<span class="pill them">With ${esc(q.name)}</span>`;
  const demo = what => `<div class="demo"><span>Prototype: the factory has to ${what}.</span>${btn('factory', 'Factory view', 'ghost sm')}</div>`;
  const note = hint => `<textarea class="note" id="note" aria-label="Note to the maker" placeholder="${hint}">${esc(S.note)}</textarea>`;
  const sampleBy = day(4 + transit(S.city));
  switch (S.stage) {
    case 'sample': return `${you}<p>${sizeState() === 'sample' ? `Send ${esc(q.name)} one item. Their sample box is made to fit it, about ${sampleBy}.` : `Hold one before you order ${fmt(qty())}. A sample arrives about ${sampleBy}.`}</p>
      <div class="acts">${sizeState() === 'sample' ? '' : btn('sample', 'Skip it', 'ghost', 'no')}${btn('sample', 'Order a sample', '', 'yes')}</div>`;
    case 'sampling': return `${them}<p>${S.round > 1 ? 'Making a new sample with your change.' : 'Making one box to your spec.'} Expected about ${sampleBy}.</p>${demo('send the sample')}`;
    case 'check': {
      const wrong = S.checks.wrong;
      return `${you}<p>Your sample is here. Put the product in and shake it. Check the fit, the colour and print, and the strength.</p>
        ${wrong ? note('What should change? e.g. 5 mm more height') : ''}
        <div class="acts">${wrong ? btn('approveSample', 'Approve anyway', 'ghost') + btn('resample', 'Ask for a new sample') : btn('check', 'Something’s wrong', 'ghost') + btn('approveSample', 'All good, approve')}</div>`;
    }
    case 'proofwait': return `${them}<p>Laying your artwork on the dieline. Nothing prints until you approve it.</p>${demo('send the proof')}`;
    case 'proof': return `${you}<p>Check the box and its dieline, and read every word. Screen colour differs from print.</p>${note('Anything to change?')}
      <div class="acts">${btn('reproof', 'Ask for a new one', 'ghost')}${btn('approveProof', 'Approve proof')}</div>`;
    case 'confirm': return `${you}${recap(a)}<div class="acts">${btn('confirm', 'Confirm order')}</div>`;
    case 'production': return `${them}<p>In hand about <b>${day(q.lead_days + transit(S.city))}</b>.</p>
      <div class="sub-steps">${PRODUCTION.map((n, i) => `<span class="${i < S.step ? 'ok' : i === S.step ? 'now' : ''}">${n}</span>`).join('')}</div>${demo('update each step')}`;
    case 'delivered': return `${you}<p>Count them and open a few cartons.</p>
      ${note('Something wrong? Describe it here')}<div class="acts">${btn('problem', 'Report a problem', 'ghost')}${btn('allgood', 'All good')}</div>`;
    case 'done': {
      const days = S.monthly ? Math.round(qty() / S.monthly * 30) : 0, lead = q.lead_days + transit(S.city), by = days - (lead + 3);
      return `${you}<p>How many boxes do you ship a month?</p><div class="seg">${[100, 250, 500, 1000].map(v => press('monthly', v, S.monthly === v, fmt(v))).join('')}</div>
        ${S.monthly ? `<div class="sheet"><b>${by > 0 ? `Reorder by ${day(by)}.` : 'Reorder now.'}</b> ${fmt(qty())} boxes last about ${days} days; new ones take ${lead}.</div>` : ''}
        <div class="acts">${btn('reorder', 'Order the same box')}</div>`;
    }
    default: return '';
  }
}

/* ---------- the factory's side of the same order ---------- */
function factoryPage() {
  if (!S.asks.some(a => a.id === S.factoryId)) S.factoryId = S.makerId || S.asks[0].id;
  const ask = S.asks.find(a => a.id === S.factoryId), m = ask.q, chosen = S.phase === 'order' && S.makerId === m.id;
  let head = 'Nothing to do', sub = ask.status === 'declined' ? 'You declined this one.' : ask.status === 'asked' ? 'Waiting on the brand.' : 'You’ve replied. Waiting on the brand.', acts = '';
  if (S.phase === 'quotes' && ask.status === 'asked') {
    head = 'New request'; sub = 'It fits what your factory makes. Send your quote to the brand once you say yes.';
    acts = btn('mDecline', 'Decline', 'ghost') + btn('mChange', 'Suggest heavier board', 'ghost') + btn('mConfirm', 'Can make it');
  } else if (S.phase === 'order' && !chosen) { sub = 'The brand went with another maker.'; }
  else if (chosen && S.stage === 'sampling') { head = 'Send a sample'; sub = S.note ? `Change asked: ${esc(S.note)}` : 'One box, to the spec below.'; acts = btn('mSample', 'Sample sent'); }
  else if (chosen && S.stage === 'proofwait') { head = 'Send the proof'; sub = S.note ? `Change asked: ${esc(S.note)}` : 'The brand approves before you print.'; acts = btn('mProof', 'Send proof'); }
  else if (chosen && S.stage === 'production') {
    head = 'On the floor'; sub = 'One tap a step. The brand sees it at once.';
    acts = S.step < PRODUCTION.length ? btn('mStep', `${PRODUCTION[S.step]}: done`) : btn('mDeliver', 'Delivered');
  }
  const talk = S.thread.filter(e => (e.t === 'maker' || e.t === 'you') && e.name === m.name);
  const touches = [...(val('extras') || []).map(k => EXTRAS[k]), ...(val('features') || []).map(k => FEATURES[k])];
  const rows = [['Design', `${design().name} (${val('design')})`], ['Inside', sizeState() === 'sample' ? `About ${sized(dims())}, measure their sample` : sized(dims())], ['Quantity', fmt(qty())],
    ['Made of', part('material')?.value], ['Board', boardText(m)], ['Print', `${PRINTS[look_()]} (${printText(m)})`],
    ['Finish', E.finish[val('finish') || 'none']], ['Extras', touches.join(', ') || 'None'],
    ['Deliver to', S.city], ['Needed', S.days ? day(S.days) : 'Flexible']];
  return `<div class="col">
    <div class="seg">${S.asks.map(a => press('asMaker', a.id, a.id === m.id, esc(a.q.name))).join('')}</div>
    <div class="card"><div class="card-h"><b>${head}</b><span>factory view</span></div><p>${sub}</p>
      <div class="spec">${rows.map(([k, v]) => `<div>${k}<b>${esc(v)}</b></div>`).join('')}</div>
      <div class="acts">${btn('showDie', 'Show dieline', 'ghost')}${acts || btn('brand', 'Back to the brand', 'ghost')}</div></div>
    ${chosen ? `<div class="card"><div class="card-h"><b>Messages</b></div>${talk.length ? talk.map(e => `<p><b>${e.t === 'you' ? 'Brand' : 'You'}:</b> ${esc(e.text)}</p>`).join('') : '<p class="muted">No messages yet.</p>'}
      <div class="reply"><input id="reply" aria-label="Reply to the brand" placeholder="Reply to the brand">${btn('mReply', 'Send', 'sm')}</div></div>` : ''}
    <p class="small muted">Snaplogo’s own factory is not in this marketplace, so it never competes for your requests.</p></div>`;
}

/* ---------- the box: 3D, dieline and every variable ---------- */
function look() {
  const print = look_(), board = val('board_colour') === 'white' ? 'white' : ({ golden: 'golden', black: '#2B2B2B', coloured: '#A8433A' })[val('kraft_shade')] || 'kraft';
  const colour = print === 'full' ? S.colour : material() === 'rigid' ? (val('wrap') === 'kraft' ? 'kraft' : 'white') : board;
  return { colour, logo: print === 'none' ? null : S.logo, logoText: print !== 'none' && !S.logo ? 'YOUR LOGO' : null,
    finish: val('finish') || 'none', title: design().name, sw: 0.7 };
}
const art = () => ({ ...design().art_recipe, ...(UI.closed ? { closed: true } : {}) });
let viewer = null;
function draw3d() {
  if (!viewer) viewer = boxArtViewer($('art'), art(), dims(), look());
  else viewer.set(art(), dims(), look());
}

const dieCache = new Map();
let geo = null, dieShown = '';
async function drawDie() {
  const s = spec();
  if (busy || !s.design) { $('die').innerHTML = '<p class="muted pad">Drawing the dieline…</p>'; dieShown = ''; return; }
  const key = JSON.stringify([s.design, s.inner_dims, s.ply, s.flute, s.features, s.insert, s.material, s.greyboard_mm, s.closure]);
  if (!dieCache.has(key)) dieCache.set(key, dielineFor(s).catch(e => ({ error: e.message })));
  const g = await dieCache.get(key);
  if (UI.show !== 'die' || spec().design !== s.design) return;
  if (g.error) { $('die').innerHTML = `<p class="muted pad">${esc(g.error)}</p>`; dieShown = ''; return; }
  geo = g;
  const shownKey = key + UI.rigidTab;
  if (shownKey === dieShown) return;
  dieShown = shownKey;
  const two = g.rigid?.board, part = two && UI.rigidTab === 'board' ? g.rigid.board : g;
  $('die').innerHTML = `${two ? `<div class="seg">${press('rigidTab', 'wrap', UI.rigidTab === 'wrap', 'Wrap paper')}${press('rigidTab', 'board', UI.rigidTab === 'board', 'Greyboard')}</div>` : ''}
    <div class="die-draw" id="diedraw"></div>${two ? '<div id="dieparts"></div>' : ''}
    <div class="die-foot"><span class="muted small">${g.exact === false ? 'Indicative drawing. ' : ''}The maker confirms the die.</span>${btn('download', 'Download SVG', 'ghost sm')}</div>`;
  renderBrandDieline($('diedraw'), part, { zoom: true });
  if (two) { const p = rigidParts(g.rigid, UI.rigidTab); if (p) $('dieparts').append(p); }
}
function dielineSVG(g) {
  const [w, h] = g.blank_mm, ink = { cut: '#101217', crease: '#C2410C', perf: '#2D6CDF' }, dash = { crease: '4 3', perf: '1.5 2' };
  const lines = g.segments.map(([x1, y1, x2, y2, k]) => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${ink[k] || ink.cut}"${dash[k] ? ` stroke-dasharray="${dash[k]}"` : ''}/>`).join('\n');
  return `<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="${w + 4}mm" height="${h + 4}mm" viewBox="-2 -2 ${w + 4} ${h + 4}" stroke-width="0.35" fill="none">\n${lines}\n</svg>\n`;
}

/* design thumbnails are drawn once and copied */
const thumbs = new Map();
function thumb(code) {
  if (!thumbs.has(code)) { const d = designs[code]; thumbs.set(code, drawBox(d.art_recipe, d.art_dims, { colour: 'kraft', sw: 1.3 })); }
  return thumbs.get(code).cloneNode(true);
}
const fillThumbs = () => document.querySelectorAll('[data-thumb]:empty').forEach(el => el.append(thumb(el.dataset.thumb)));

function renderStage() {
  if (S.phase === 'ask' || S.phase === 'need' || !hasDesign()) return;
  $('viewbar').innerHTML = `<div class="seg">${press('show', '3d', UI.show === '3d', '3D')}${press('show', 'die', UI.show === 'die', 'Dieline')}</div>
    ${UI.show === '3d' ? press('closed', '', UI.closed, UI.closed ? 'Closed' : 'Open', 'lid') : ''}`;
  $('art').hidden = UI.show !== '3d'; $('die').hidden = UI.show !== 'die';
  $('stage').classList.toggle('dieline-on', UI.show === 'die');
  if (UI.show === '3d') draw3d(); else drawDie();
}

/* ---------- render ---------- */
function yourTurn(s) {
  if (['need', 'rec', 'results'].includes(s.phase) || (s.phase === 'own' && !s.own.busy)) return true;
  if (s.phase === 'quotes') return s.asks.every(a => a.status !== 'asked') || s.asks.some(a => a.status === 'confirmed' || a.status === 'changed');
  return s.phase === 'order' && ['sample', 'check', 'proof', 'confirm', 'delivered', 'done'].includes(s.stage);
}
const STATUS = { ask: 'Not started', need: 'A few questions', rec: 'Board recommended', results: 'Ready to send', quotes: 'Waiting for makers' };
const ORDER_STATUS = { sample: 'Maker chosen', sampling: 'Sample being made', check: 'Check your sample', proofwait: 'Proof coming', proof: 'Approve the proof', confirm: 'Ready to order', production: 'Being made', delivered: 'Arrived', done: 'Complete' };
function statusOf(s) {
  if (s.phase === 'browse') return 'Looking at makers';
  if (s.phase === 'own') return s.own.busy ? 'Reading your files' : !(s.own.type && s.f.quantity) ? 'A few questions' : s.cityGiven ? 'Makers found' : 'Pick a city';
  if (s.phase === 'order') return ORDER_STATUS[s.stage];
  const prices = s.asks.filter(a => a.status === 'confirmed' || a.status === 'changed').length;
  if (s.phase === 'quotes' && s.asks.every(a => a.status === 'declined')) return 'Everyone declined';
  if (s.phase === 'results' && !s.cityGiven) return 'Pick a city';
  if (s.phase === 'results' && !DEMO) return 'Makers found';
  return s.phase === 'quotes' && prices ? `${prices} can make it` : STATUS[s.phase];
}
const titleOf = s => s.phase === 'ask' ? 'New box' : s.phase === 'browse' ? `${KINDS[s.kind].label} makers` : s.phase === 'own' ? s.own.read.what || 'Your design' : s.rec && !s.rec.product.generic ? s.rec.product.label
  : s.f.design ? design(s).name : 'New box';

function renderRail() {
  const list = orders.map(o => ({ id: o.id, s: o.id === current ? S : o.state })).filter(o => o.s && o.s.phase !== 'ask').reverse();
  $('rail').innerHTML = `<span class="brand">snaplogo<i></i></span><button type="button" class="new" data-act="newBox">+ New box</button><h4>Your boxes</h4>
    ${list.length ? list.map(o => `<button type="button" class="order" data-act="open" data-v="${o.id}" aria-current="${o.id === current}">
      <b>${esc(titleOf(o.s))}</b><span>${statusOf(o.s)}</span>${yourTurn(o.s) ? '<i title="Your turn"></i>' : ''}</button>`).join('') : '<p class="small muted" style="padding:0 8px">Nothing yet.</p>'}`;
}
function renderTop() {
  const asking = S.phase === 'ask';
  if (asking) {
    $('top').innerHTML = `<span class="brand">snaplogo<i></i></span>
      <button type="button" class="icon-btn menu" data-act="rail">Your boxes</button>`;
    return;
  }
  $('top').innerHTML = `<button type="button" class="icon-btn menu" data-act="rail">☰ Boxes</button>
    <span class="title">${asking ? '' : esc(titleOf(S))}</span>
    ${S.asks.length ? `<div class="role">${press('brand', '', S.view !== 'maker', 'Brand')}${press('factory', '', S.view === 'maker', 'Factory')}</div>` : ''}`;
}
function threadHTML() {
  if (S.phase === 'ask') return `<div class="hero"><h1>What are you packing?</h1>${DEMO ? '<p>I engineer the board and find factories that can make it. You pick the design.</p>'
    : '<p class="pitch">AI matching as per your specification and instant quotation</p><span class="point" aria-hidden="true">↓</span>'}</div>`;
  if (S.view === 'maker' && S.asks.length) return factoryPage();
  const stop = working() ? S.thread.findIndex(e => e.t === 'rec') : -1;           // the answer follows the work
  const list = stop < 0 ? [...S.thread] : S.thread.slice(0, stop);
  const at = list.findIndex(e => e.t === 'rec'), found = list.findIndex(e => e.t === 'results');
  if (at >= 0 && found > at) list.splice(at, 0, ...list.splice(found, 1));
  return `<div class="col">${list.map((e, i) => {
    const inner = CARDS[e.t] ? CARDS[e.t]() : e.t === 'maker' ? `<b>${esc(e.name)}</b>${esc(e.text)}` : e.t === 'you' && e.name ? `<span class="small muted">To ${esc(e.name)}</span><br>${esc(e.text)}` : esc(e.text);
    return inner ? `<div data-i="${i}" ${CARDS[e.t] ? '' : `class="msg ${e.t}"`}>${inner}</div>` : '';
  }).join('')}${stop < 0 ? '' : trace()}</div>`;
}
function placeholder() {
  if (S.phase === 'ask') return 'Try: 1,000 boxes for soy candles';
  if (S.phase === 'own') return 'How many boxes?';
  if (S.phase === 'browse') return 'What goes inside, how many?';
  if (S.phase === 'order') return `Message ${chosenAsk().q.name}`;
  if (S.phase === 'need') return DEMO ? 'Or type it: “set of 4, by courier, logo”' : 'Or type it: “by courier”';
  if (S.phase === 'quotes') return 'Change something to ask again';
  return DEMO ? 'Try “very fragile”, “set of 4” or “matte”' : 'Try “matte”, “full colour” or “white”';
}
let startDrawn = false;
function renderStart() {
  if (S.phase !== 'ask') { $('examples').innerHTML = ''; startDrawn = false; return; }
  if (startDrawn) return;
  startDrawn = true;
  const starts = DEMO ? `<h2>Or start from a design</h2>
    ${PICK_FAMILIES.map(k => `<button type="button" class="fam" data-act="startFamily" data-v="${k}"><span class="thumb" data-thumb="${familyOf(k).hero}"></span><b>${familyOf(k).label}</b><span>${inFamily(k).length} designs</span></button>`).join('')}`
    : `<p class="small muted upload">AI reads your files. They’re saved only when you WhatsApp a maker.</p>
    <h2>Find manufacturers here</h2><div class="kinds">${Object.entries(KINDS).map(([id, k]) => `<button type="button" class="fam" data-act="browse" data-v="${id}"><span class="thumb" data-thumb="${k.thumb}"></span><b>${k.label}</b><span>${findMakers({ types: k.types, qty: Infinity, print: null, finishes: [], ply: 0, need: Infinity, travel: 0 }).fits.length} makers</span></button>`).join('')}</div>`;
  $('examples').innerHTML = starts;
  fillThumbs();
}

let rendering = false;
function render(follow = false) {
  const before = S.phase;
  settle();
  if (before !== 'results' && S.phase === 'results') follow ||= true;           // show the makers from the top
  const open = [...document.querySelectorAll('details[open]')].map(d => d.dataset.k);
  const asking = S.phase === 'ask';
  $('app').classList.toggle('asking', asking);
  $('app').classList.toggle('browsing', S.phase === 'browse');
  $('app').classList.toggle('no-stage', S.phase === 'browse' || S.phase === 'own' || S.phase === 'need' || (S.phase === 'rec' && !hasDesign()));
  // keep what's being typed in the thread when the recommendation arrives
  const active = document.activeElement, typing = active && $('thread').contains(active) && active.matches('input:not([type=checkbox]), textarea, select') && !follow ? active.id : null;
  const caret = typing ? active.selectionStart : null;
  rendering = true; $('thread').innerHTML = threadHTML(); rendering = false;
  open.forEach(k => { const d = document.querySelector(`details[data-k="${k}"]`); if (d) d.open = true; });
  if (typing && $(typing)) { $(typing).focus(); if (caret != null && $(typing).type !== 'number') $(typing).setSelectionRange?.(caret, caret); }
  $('composer').hidden = S.view === 'maker' && !asking;
  $('ask').placeholder = placeholder();
  fillThumbs(); renderStart(); renderRail(); renderTop(); renderStage();
  if (follow) requestAnimationFrame(() => {
    const found = document.querySelector('.col .card.results');
    const last = follow === 'rec' ? document.querySelector('.trace, .card.results, .card.rec') : found || [...document.querySelectorAll('.col > *')].pop();
    const row = last?.closest('.col > *') || last;                     // its row clears the sticky preview
    if (row) row.scrollIntoView({ block: row.offsetHeight > 360 ? 'start' : 'nearest', behavior: 'auto' });
  });
}

/* ---------- orders in the rail ---------- */
function load(state) {
  seq += 1; busy = false; geo = null; dieShown = ''; UI.draft = null; UI.picking = false; UI.family = null; UI.workingUntil = 0;
  for (const k of Object.keys(S)) delete S[k];
  Object.assign(S, structuredClone(state));
  UI.show = '3d';
  if (['need', 'rec', 'results'].includes(S.phase)) refresh();
}
const stash = () => { orders.find(o => o.id === current).state = structuredClone(S); };
function openOrder(id) { stash(); current = id; load(orders.find(o => o.id === id).state); }
function addOrder(state) { stash(); current = nextId++; orders.push({ id: current, state: null }); load(state); }

/* ---------- what you type ---------- */
async function submit(text) {
  text = text.trim();
  if (!text) return;
  $('ask').value = ''; grow();
  if (S.phase === 'ask') { start(text); return render(true); }
  if (S.phase === 'order') { say(text, 'you', chosenAsk().q.name); put('order'); return render(true); }
  const got = parse(text);
  if (S.phase === 'browse') {                               // how many, where and when filter the list; anything else is a new box
    const keys = Object.keys(got);
    if (keys.length && keys.every(k => ['quantity', 'city', 'days'].includes(k))) {
      if (got.quantity) S.f.quantity = got.quantity;
      if (got.city) { S.city = got.city; S.cityGiven = true; }
      if (got.days !== undefined) S.days = got.days;
      return render();
    }
    S.thread = []; S.kind = null; start(text); return render(true);
  }
  say(text, 'you');
  if (S.phase === 'own') {                                  // their box is decided: only how many, where and when
    if (got.quantity) S.f.quantity = got.quantity;
    if (got.city) { S.city = got.city; S.cityGiven = true; }
    if (got.days !== undefined) S.days = got.days;
    if (!got.quantity && !got.city && got.days === undefined) say('Tell me how many, which city or by when. The box type and size are on the card.');
    put('own');
    return render(true);
  }
  // "about 800 g" typed while the packed weight is being asked answers it
  const weighed = !DEMO && S.phase === 'need' && text.match(/(\d+(?:\.\d+)?)\s*(kg|g|gm|grams?)\b/i);
  if (weighed) {
    const grams = +weighed[1] * (weighed[2].toLowerCase() === 'kg' ? 1000 : 1);
    got.weight = grams < 500 ? 'lt0.5' : grams <= 2000 ? '0.5-2' : grams <= 7000 ? '2-7' : grams <= 15000 ? '7-15' : 'gt15';
    S.answers.weight = got.weight;
  }
  // a new product? ask the server what these words name
  let product = null;
  if (!Object.keys(got).length) {
    const r = await recommend({ text, fields: {} }).catch(() => null);
    if (r && !r.product.generic) product = r.product.id;
    if (!product && !/set of|per box|\d+\s*(ml|g|kg)\b/i.test(text)) {
      say(DEMO ? 'Tell me what goes inside, or try “very fragile”, “set of 4”, “matte” or “drawer box”.' : 'Tell me what goes inside, or try “matte”, “full colour” or “drawer box”.');
      return render(true);
    }
  }
  if (product && product !== S.product) { switchProduct(product); S.text = text; apply(got); refresh(true); return render(true); }
  S.text = text;
  if (!weighed && /\d+\s*(ml|g|kg)\b/i.test(text)) { delete S.answers.variant; clearSize(); }     // a standard size named: read it again
  apply(got);
  if (S.phase === 'quotes') withdraw();
  else if (S.phase === 'need') put('need');
  else if (S.phase === 'rec') put('rec');
  else { put('rec'); put('results'); }
  refresh(); render(['rec', 'results'].includes(S.phase) ? 'rec' : true);
}

/* ---------- actions ---------- */
const afterSample = () => look_() === 'none' ? 'confirm' : 'proofwait';
const step = stage => { S.stage = stage; put('order'); render(true); };
function reply(id, status) {
  const a = S.asks.find(x => x.id === id);
  a.status = status;
  if (status === 'declined') S.declined.push(id);
}
function afterReplies() { put('quotes'); }
const makerName = () => chosenAsk().q.name;

const ACT = {
  rail: () => $('app').classList.toggle('open'),
  newBox: () => { $('app').classList.remove('open'); if (S.phase !== 'ask') addOrder(FRESH); UI.family = null; UI.picking = false; render(); window.scrollTo(0, 0); },
  open: v => { $('app').classList.remove('open'); if (+v !== current) openOrder(+v); render(true); },
  startFamily: k => {                                     // start from a drawing instead of a sentence
    say(`A ${familyOf(k).label.toLowerCase()}, please.`, 'you');
    S.f.design = familyOf(k).hero;
    begin(); render(true);
  },
  product: id => { switchProduct(id); render(true); },
  browse: kind => {
    if (S.phase !== 'ask' && S.phase !== 'browse') addOrder(FRESH);
    S.phase = 'browse'; S.kind = kind; S.thread = [{ t: 'browse' }];
    render(); window.scrollTo(0, 0); $('thread').scrollTop = 0;
  },
  need: v => {
    const [k, x] = v.split(':');
    if (k === 'count' || k === 'weight') setAnswer(k, x); else setField(k, k === 'quantity' ? +x : x);
  },
  skipNeed: () => { S.skipped = true; showRec(); render('rec'); },
  pickSize: id => { clearSize(); S.answers.variant = id; specChanged(); },
  roughSize: id => { clearSize(); S.answers.variant = id; S.sizeBy = 'unsure'; specChanged(); },
  sizeMode: mode => { clearSize(); if (!S.rec.product.generic) delete S.answers.variant; S.sizeBy = mode; specChanged(); },
  resize: () => { clearSize(); delete S.answers.variant; specChanged(); },
  sizeOf: v => { S.sizeOf = v; S.typed = ['', '', '']; render(); },
  unit: u => { S.typed = S.typed.map(x => x === '' ? '' : String(+(x * UNITS[S.unit] / UNITS[u]).toFixed(2))); UI.draft = null; S.unit = u; render(); },
  pantone: () => setField('pantone', val('pantone') ? undefined : true),

  /* the preview */
  show: v => { UI.show = v; dieShown = ''; renderStage(); },
  showDie: () => { UI.show = 'die'; dieShown = ''; renderStage(); window.scrollTo(0, 0); },
  closed: () => { UI.closed = !UI.closed; renderStage(); },
  rigidTab: v => { UI.rigidTab = v; drawDie(); },
  profile: v => showProfile(+v),
  closeProfile: () => $('profile').close(),
  homeCity: () => { S.city = 'Bengaluru'; render(); },
  family: v => {
    UI.family = v;
    const list = v === 'suits' ? [] : offered(v).filter(d => !S.rec.undrawable?.includes(d.code));
    // a family with one box, or one of that very name, is picked by its name; the others stay below to switch to
    const named = list.length === 1 ? list[0] : list.find(d => d.name === familyOf(v)?.label);
    if (!named || named.code === S.f.design) return render();
    UI.picking = true;
    setField('design', named.code);
  },
  design: v => { UI.picking = false; if (v !== S.f.design) setField('design', v); else render(); },
  redesign: () => { UI.picking = true; render(); },
  dropMethod: () => setField('print_method', undefined),
  useOurs: k => {                                        // a new material brings its own board
    [...EDIT_KEYS[k], ...(k === 'material' ? EDIT_KEYS.board : [])].forEach(x => delete S.f[x]);
    UI.draft = null; specChanged();
  },
  allDesigns: () => { UI.allDesigns = !UI.allDesigns; render(); },
  toggle: v => { const [k, x] = v.split(':'); const now = val(k) || []; setField(k, now.includes(x) ? now.filter(y => y !== x) : [...now, x]); },
  download: () => {
    if (!geo) return;
    const a = document.createElement('a');
    const sheet = geo.rigid?.board && UI.rigidTab === 'board' ? geo.rigid.board : geo;   // a rigid box has two sheets
    a.href = URL.createObjectURL(new Blob([dielineSVG(sheet)], { type: 'image/svg+xml' }));
    a.download = `dieline-${val('design')}-${dims().join('x')}${geo.rigid?.board ? `-${UI.rigidTab === 'board' ? 'greyboard' : 'wrap'}` : ''}.svg`;
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    toast('Dieline saved, full size in mm');
  },

  fixLimit: i => {
    const limit = S.rec.limits[i];
    if (limit.line === 'design') { UI.picking = true; render(); const d = document.querySelector('details.rec'); if (d) d.open = true; return document.querySelector('.alts')?.scrollIntoView({ block: 'center', behavior: 'smooth' }); }
    for (const [k, v] of Object.entries(limit.set)) { if (v === null) delete S.f[k]; else S.f[k] = v; }
    UI.draft = null; specChanged();
  },
  findOthers: () => { S.repeat = null; S.unpicked = []; render(true); },
  fixDate: () => { S.days = 0; render(true); },
  fixPicks: () => { [...ADVANCED, 'material'].forEach(k => delete S.f[k]); specChanged(); },
  send: () => {
    if (!hasDesign() || !sizeOk() || !picked().length) return;
    if (!S.cityGiven) { toast('Choose the delivery city'); return $('q-city')?.focus(); }
    S.name = $('name').value.trim(); S.phone = $('phone').value.trim();
    if (!S.name || S.phone.replace(/\D/g, '').length < 10) { $(S.name ? 'phone' : 'name').focus(); return toast('Add your name and a 10-digit number'); }
    S.asks = picked().map(q => ({ id: q.id, status: 'asked', q }));
    who = { name: S.name, phone: S.phone };
    try { localStorage.setItem('qs-who', JSON.stringify(who)); } catch { /* storage is off */ }
    S.phase = 'quotes'; S.thread = S.thread.filter(e => e.t !== 'results');
    put('quotes'); render(true);
  },
  simulate: () => {
    const plan = ['confirmed', 'changed', 'declined'];
    S.asks.filter(a => a.status === 'asked').forEach((a, i) => reply(a.id, plan[i % 3]));
    afterReplies(); render(true);
  },
  askSpare: id => { const q = match().ranked.find(x => x.id === id); S.asks.push({ id, status: 'asked', q }); put('quotes'); render(true); },
  choose: id => {
    S.makerId = id; S.phase = 'order'; S.sampled = false; S.round = 1; S.checks = {}; S.note = ''; S.step = 0; S.problem = '';
    step('sample');
  },
  sample: v => { S.sampled = v === 'yes'; step(S.sampled ? 'sampling' : afterSample()); },
  check: () => { S.checks = { wrong: true }; render(); },
  resample: () => { if (!S.note.trim()) return toast('Say what should change'); S.round += 1; S.checks = {}; step('sampling'); },
  approveSample: () => { S.note = ''; step(afterSample()); },
  reproof: () => { if (!S.note.trim()) return toast('Say what should change'); step('proofwait'); },
  approveProof: () => { S.note = ''; step('confirm'); },
  confirm: () => { S.step = 0; step('production'); },
  problem: () => { if (!S.note.trim()) return toast('Describe the problem first'); S.problem = S.note; S.note = ''; say(S.problem, 'you', makerName()); put('order'); render(true); },
  allgood: () => { S.note = ''; step('done'); },
  monthly: v => { S.monthly = +v; render(); },
  reorder: () => {
    const from = structuredClone(S), a = from.asks.find(x => x.id === from.makerId);
    addOrder({ ...structuredClone(FRESH), text: from.text, product: from.product, answers: from.answers, f: from.f, rec: from.rec, sizeBy: from.sizeBy,
      city: from.city, cityGiven: from.cityGiven, colour: from.colour, logo: from.logo, logoName: from.logoName,
      name: from.name, phone: from.phone, repeat: { maker: a.id },
      phase: 'results', thread: [] });
    say(`Same box, same maker. ${a.q.name} already has your die and plates.`);
    put('results'); render(true);
  },

  brand: () => { S.view = 'brand'; UI.show = '3d'; render(true); },
  factory: () => {                                        // open on whoever has something to do
    S.view = 'maker'; S.factoryId = S.phase === 'order' ? S.makerId : (S.asks.find(a => a.status === 'asked') || S.asks[0]).id;
    render(); $('thread').scrollTop = 0;
  },
  asMaker: id => { S.factoryId = id; render(); },
  mConfirm: () => { reply(S.factoryId, 'confirmed'); afterReplies(); S.view = 'brand'; render(true); toast(`${S.asks.find(a => a.id === S.factoryId).q.name} can make it`); },
  mChange: () => { reply(S.factoryId, 'changed'); afterReplies(); S.view = 'brand'; render(true); toast('A maker suggested a change'); },
  mDecline: () => { reply(S.factoryId, 'declined'); afterReplies(); S.view = 'brand'; render(true); toast('A maker declined'); },
  mSample: () => { S.view = 'brand'; S.checks = {}; step('check'); },
  mProof: () => { S.view = 'brand'; S.note = ''; UI.show = 'die'; dieShown = ''; step('proof'); },
  mStep: () => { S.view = 'brand'; S.step += 1; step('production'); },
  mDeliver: () => { S.view = 'brand'; S.note = ''; step('delivered'); },
  mReply: () => { const v = $('reply').value.trim(); if (!v) return; say(v, 'maker', makerName()); put('order'); render(); },
};

/* ---------- events ---------- */
document.addEventListener('click', e => {
  const a = e.target.closest('[data-contact]');
  if (!a) return;
  const q = search();
  if (a.dataset.contact === 'whatsapp' && S.phase !== 'browse') sendBox(e, a, listed.get(+a.dataset.maker).m, q);
  recordContact(a.dataset.contact, +a.dataset.maker, { box: S.phase === 'browse' ? S.kind : q.types[0], qty: q.qty === Infinity ? null : q.qty, city: S.cityGiven ? S.city : null });
});
document.addEventListener('click', e => {
  const t = e.target.closest('[data-act]');
  if (!t || t.disabled) return;
  if (document.activeElement?.matches(HALF_TYPED)) document.activeElement.blur();   // read it first
  ACT[t.dataset.act]?.(t.dataset.v);
});
$('profile').addEventListener('click', e => { if (e.target === e.currentTarget) e.currentTarget.close(); });     // a tap outside closes it
document.addEventListener('error', e => { if (e.target.closest?.('.shots')) e.target.parentElement.remove(); }, true);
document.addEventListener('input', e => {
  const t = e.target;
  if (t.id === 'ask') grow();
  if (t.id === 'note') S.note = t.value;
  if (t.id === 'name') S.name = t.value;
  if (t.id === 'phone') S.phone = t.value;
  if (t.dataset.typed !== undefined) S.typed[+t.dataset.typed] = t.value;
  if (t.dataset.draft !== undefined) { UI.draft = UI.draft || []; UI.draft[+t.dataset.draft] = t.value; }
  if (t.dataset.layer !== undefined) { UI.layers = UI.layers || {}; UI.layers[t.dataset.layer] = t.value; }
  if (t.dataset.ownsize !== undefined) S.own.size[+t.dataset.ownsize] = t.value === '' ? '' : String(+(t.value * UNITS[S.unit]).toFixed(2));
});
// a press must not blur a half-typed field first: that redraws the card and the press is lost
const HALF_TYPED = 'input[data-typed], input[data-draft], input[data-num="quantity"], input[data-ownsize], input[data-bs], input[data-layer]';
// an edited size applies when the three boxes are left, or on Enter
document.addEventListener('focusout', e => {
  if (rendering || !UI.draft || e.target.dataset?.draft === undefined || e.relatedTarget?.dataset?.draft !== undefined) return;
  const mm = [0, 1, 2].map(i => Math.round(Math.min(1500, Math.max(10, parseFloat(UI.draft[i] ?? dims()[i] / UNITS[S.unit]) * UNITS[S.unit])) * 10) / 10);
  UI.draft = null;
  if (mm.every(v => v > 0) && String(mm) !== String(dims())) setField('inner_dims', mm); else render();
});
document.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.dataset?.draft !== undefined) e.target.blur(); });
// typed layers apply when their fields are all left, or on Enter
document.addEventListener('focusout', e => {
  if (!rendering && UI.layers && e.target.dataset?.layer !== undefined && e.relatedTarget?.dataset?.layer === undefined) applyLayers();
});
document.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.dataset?.layer !== undefined) e.target.blur(); });
// their design's size prices the box once its three fields are left, or on Enter
document.addEventListener('focusout', e => {
  if (!rendering && e.target.dataset?.ownsize !== undefined && e.relatedTarget?.dataset?.ownsize === undefined) specChanged();
});
document.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.dataset?.ownsize !== undefined) e.target.blur(); });
document.addEventListener('mousedown', e => { if (e.target.closest('[data-act]') && document.activeElement?.matches(HALF_TYPED)) e.preventDefault(); });
document.addEventListener('change', async e => {
  const t = e.target;
  if (t.dataset.pick) { S.unpicked = t.checked ? S.unpicked.filter(id => id !== t.dataset.pick) : [...S.unpicked, t.dataset.pick]; return render(); }
  if (t.dataset.q) {
    const k = t.dataset.q; t.blur();
    if (k === 'usage' || k === 'print_look') return setField(k, t.value);
    if (k === 'variant') S.sizeBy = S.rec.product.generic ? 'unsure' : null;
    return setAnswer(k, t.value);
  }
  if (t.dataset.typed !== undefined) {
    S.typed[+t.dataset.typed] = t.value;
    if (applyTyped()) specChanged();
    else if (!DEMO && t.value === '' && sizeOk()) { delete S.f.inner_dims; delete S.answers.my_dims; specChanged(); }
    return;
  }
  if (t.dataset.shade !== undefined) {
    const v = t.value; t.blur();
    if (E.kraft_shade[v]) { S.f.kraft_shade = v; return setField('board_colour', 'kraft'); }
    delete S.f.kraft_shade; return setField('board_colour', v);
  }
  if (t.dataset.bs !== undefined) {
    if (t.value === '') return;
    const v = Math.min(40, Math.max(3, Math.round(+t.value * 2) / 2));
    if (v !== +t.value) toast(`Burst strength goes from 3 to 40 in steps of 0.5, so we used ${v}`);
    t.blur(); return setField('strength', `bs_${String(v).replace('.', '_')}`);
  }
  if (t.dataset.field) {
    const v = /^-?\d+(\.\d+)?$/.test(t.value) ? +t.value : t.value;
    t.blur();
    return setField(t.dataset.field, v);
  }
  if (t.dataset.num === 'quantity') { const v = Math.round(+t.value); if (v > 0) setField('quantity', Math.min(1000000, v)); return; }
  if (t.dataset.city !== undefined) { if (!t.value) return; S.city = t.value; S.cityGiven = true; t.blur(); return render(); }
  if (t.dataset.days !== undefined) { S.days = +t.value; t.blur(); return render(); }
  if (t.dataset.owntype !== undefined) {
    S.own.type = t.value; t.blur();
    ADVANCED.filter(k => !CARRIED.includes(k)).forEach(k => delete S.f[k]);      // the old type's board means nothing now
    S.own.rec = null;
    const s = S;
    await suggestBoard(s);
    return render();
  }
  if (t.id === 'own') { const list = [...t.files]; t.value = ''; if (list.length) readOwn(list); return; }
});
function grow() { const a = $('ask'); a.style.height = 'auto'; a.style.height = `${Math.min(120, a.scrollHeight)}px`; }
$('composer').addEventListener('submit', e => { e.preventDefault(); submit($('ask').value); });
$('ask').addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); submit(e.target.value); } });

render();
