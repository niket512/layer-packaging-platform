/* Manufacturers first (/suppliers/): an assistant's workspace. A brand asks for makers, types or attaches their box, or
   picks from the home screen; the reply carries the makers, and what was read narrows them. What's still needed is
   asked when they tap WhatsApp, and the message opens written out, with a link to their details, files and dieline.
   Each search is a task, kept on this device only. */
import { esc } from '/shared/util.js';
import { drawBox } from '/shared/boxart.js';
import { $, fmt, loadCatalog, readFiles, readText, rankBrief, understandText, PRINTS, USED, UNITS, EXTRAS, FEATURES } from '/find/model.js';
import { typesFor, loadMakers, findMakers, maker, recordContact, every } from '/find/directory.js';
import { share, shared } from '/find/share.js';
import { parseText, prepare, fileFields, lookIn } from '/find/read.js';
import { track, trackVisit, sendNow } from '/find/track.js';
import { WA_ICON, contactTag, portfolioLink, nameLink, days, shotsOf, facts, whoHead, typesOf, cardBody, profileRows, MAKES, initials, offers, SHOWN } from '/find/card.js';

const HERE = 'https://studio.snaplogo.in/suppliers/';
const KINDS = { rigid: { label: 'Rigid', types: ['rigid'] }, corrugated: { label: 'Corrugated', types: ['mailer', 'shipping'] },
  carton: { label: 'Mono carton', types: ['mono'] } };
const EVERY = ['mailer', 'shipping', 'mono', 'rigid', 'food', 'tray_sleeve', 'die_cut', 'inserts', 'paper_bag', 'paper_tube'];
const AREA = 'in Bengaluru, Mumbai and Delhi NCR';
/* what a search asks for, as the capability keys of makers-all.json (Y = stated on their listing, M = likely) */
const FAMILY = { rigid: 'rigid', corrugated: 'corrugated', carton: 'mono_carton' };
const PRINT_KEYS = ['offset', 'uv_offset', 'digital', 'screen', 'flexo', 'litho_lam', 'pantone'];
const FINISH_KEYS = { matte_lam: ['lam_matte'], gloss_lam: ['lam_gloss'], varnish: ['varnish'], soft_touch: ['soft_touch'],
  foil: ['foil'], cold_foil: ['foil'], spot_uv: ['spot_uv'], emboss: ['emboss'], deboss: ['emboss'], metallic_ink: ['metallic_ink'], raised_uv: ['raised_uv'] };
const FINISH_WORDS = { matte_lam: 'matte', gloss_lam: 'gloss', varnish: 'varnish', soft_touch: 'soft-touch', foil: 'foil', cold_foil: 'cold foil',
  spot_uv: 'spot UV', emboss: 'emboss', deboss: 'deboss', metallic_ink: 'metallic ink', raised_uv: 'raised UV' };
/* studio design code -> [family, capability key, words] */
const DESIGN_KEY = { TUCK: ['mono_carton', 'tuck_end', 'tuck-end'], WINDOW: ['mono_carton', 'window', 'window carton'],
  '0427': ['corrugated', 'mailer', 'mailer'], '0201': ['corrugated', 'rsc', 'shipping carton'], '0300': ['rigid', 'lid_base', 'lid and base'],
  'R-BOOK': ['rigid', 'book_magnetic', 'magnetic book box'], '0509': ['rigid', 'drawer', 'drawer box'] };
/* a pouch in what they typed or a file's reading: searched on the pouch capabilities, not the box types */
const POUCH = /pouch|sachet|doypack|doy pack|stand-?up bag/i;
/* packaging we do not list, so a reply says so instead of showing other makers */
const NOT_BOX = /\b(bags?|jars?|bottles?|labels?|stickers?|cups?|wraps?)\b/i;
const NOT_CONTAINER = /\b(bags?|jars?|bottles?|labels?|stickers?|cups?)\b/i;   // for wraps: “kraft wrap” is a wrap, “kraft paper bags” is not
/* words that name a box kind or a city, for when the reader leaves them out */
const KIND_WORDS = { corrugated: /corrugat|mailer|shipping carton|\brsc\b|e-?commerce box/i, carton: /mono ?carton|tuck[- ]end|folding carton|duplex/i, rigid: /rigid|magnetic|lid and base|drawer box|gift box/i };
const CITY_WORDS = { Bengaluru: /bengaluru|bangalore|blr/i, Mumbai: /mumbai|bombay/i, 'Delhi NCR': /delhi|\bncr\b|noida|gurgaon|gurugram|faridabad/i };
/* what a brand says the box is wrapped in */
const WRAP_WORDS = [[/textur|texture/i, 'textured'], [/kraft/i, 'kraft'], [/velvet/i, 'velvet'], [/leather/i, 'leather'], [/colou?red paper|speciality paper|specialty paper/i, 'coloured paper'], [/printed art|art paper|art wrap/i, 'printed art']];
const WRAP_LABEL = { textured: 'Textured wrap', kraft: 'Kraft wrap', velvet: 'Velvet wrap', leather: 'Leather wrap', 'coloured paper': 'Coloured paper wrap', 'printed art': 'Printed art wrap' };
/* the same names spelled a little wrong (rigd, mailr, texured): read as that name, and say what was read */
const KIND_TERMS = { corrugated: ['corrugated', 'mailer'], carton: ['carton', 'monocarton'], rigid: ['rigid', 'magnetic', 'drawer'] };
const WRAP_TERMS = { textured: ['textured', 'texture'], kraft: ['kraft'], velvet: ['velvet'], leather: ['leather'] };
const WORDS = text => String(text).toLowerCase().match(/[a-z]{4,}/g) || [];
const edits = (a, b) => { const d = Array.from({ length: b.length + 1 }, (_, j) => j); for (let i = 1; i <= a.length; i++) { let diag = d[0]; d[0] = i; for (let j = 1; j <= b.length; j++) { const up = d[j]; d[j] = Math.min(up + 1, d[j - 1] + 1, diag + (a[i - 1] === b[j - 1] ? 0 : 1)); diag = up; } } return d[b.length]; };
const near = (w, term) => w[0] === term[0] && edits(w, term) <= (term.length >= 8 ? 2 : term.length >= 5 ? 1 : 0);
/* {word, key, exact} for the first word close to a name in the table; none for a pouch or a bag, which are not boxes we read this way */
function fuzzyOf(text, table) {
  if (POUCH.test(text) || NOT_CONTAINER.test(text)) return null;
  for (const w of WORDS(text)) for (const [key, terms] of Object.entries(table)) {
    const t = terms.find(x => near(w, x));
    if (t) return { word: w, key, exact: w === t };
  }
  return null;
}
/* common words a brand types around a box; a longer word outside these is one we did not catch */
const KNOWN_WORDS = new Set(`hello hi there thanks thank please okay yeah sure what when where which show tell need want make made have give send
  packing packaging quote quotes price prices rate rates cost quantity minimum order orders lead time days sample samples design
  custom print printed color colour colours box boxes carton cartons pieces piece units only instead back change another other more less
  bigger smaller cheaper better with from that this about some many much size sizes mumbai bengaluru bangalore bombay delhi noida gurgaon
  gurugram faridabad full mixed look help info information ready start ideas idea cheap best good great fine does would could should will
  looking find makers maker manufacturer manufacturers pouch pouches lid base made`.split(/\s+/));
/* a city name spelled a little wrong: only names of 6+ letters, so short words cannot match */
const CITY_TERMS = { Bengaluru: ['bengaluru', 'bangalore'], Mumbai: ['mumbai', 'bombay'], 'Delhi NCR': ['gurgaon', 'gurugram', 'faridabad'] };
function cityTypo(text) {
  if (POUCH.test(text) || NOT_BOX.test(text)) return null;
  for (const w of WORDS(text).filter(x => x.length >= 6)) for (const [key, terms] of Object.entries(CITY_TERMS))
    if (terms.some(t => w[0] === t[0] && edits(w, t) <= 1 && w !== t)) return { word: w, key };
  return null;
}
/* a word is known when it is a known word, or a close spelling of one (mnufacturers → manufacturers) */
const knownWord = w => KNOWN_WORDS.has(w) || [...KNOWN_WORDS].some(k => k[0] === w[0] && edits(w, k) <= (w.length >= 8 ? 2 : 1));
const unknownWord = text => WORDS(text).find(w => !knownWord(w)) || '';
const MAX_FILES = 4;

const kept = (k, v) => {
  try { if (v === undefined) return JSON.parse(sessionStorage.getItem(k)); sessionStorage.setItem(k, JSON.stringify(v)); } catch { /* blocked */ }
  return null;
};
/* chance, never paid: one draw for the visit, so the list holds still on a reload */
const seed = kept('suppliers.seed') || 1 + Math.floor(Math.random() * 1e9);
kept('suppliers.seed', seed);
const turn = id => [...`${id}:${seed}`].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261);

const asked = new URLSearchParams(location.search).get('made');
let filter = 'all', find = '';
const BLANK = { made: null, design: null, unit: 'in', size: ['', '', ''], qty: '', print: null, ply: '', usage: null, finish: 'none', extras: [], features: [], note: '', city: null, pouch: '', wrap: null };
const need = structuredClone(BLANK);
let files = [], who = null, allDesigns = false, moreOpen = false, sending = false, ready = null, pointing = false, went = true;
const listed = new Map(), told = new Set();
const store = (k, v) => {
  try { if (v === undefined) return JSON.parse(localStorage.getItem(k)); localStorage.setItem(k, JSON.stringify(v)); } catch { /* blocked */ }
  return null;
};
let tasks = store('suppliers.tasks') || [], task = null, turns = [];
let reading = false, visit = 0, shown = 9;
let contacted = store('suppliers.contacted') || [];
let compare = kept('suppliers.compare') || [];        // makers picked to compare side by side, up to four

/* ---------- the makers in a reply ---------- */
const contact = (m, sm = 'sm') => m.whatsapp ? `<button type="button" class="btn ${sm} wa" data-act="ask" data-v="${m.id}">${WA_ICON}WhatsApp</button>`
  : m.phone ? `<a class="btn ${sm} ghost" ${contactTag(m, 'call')} href="tel:${esc(m.phone.replace(/[^\d+]/g, ''))}">Call</a>` : '';
const kindTypes = () => filter === 'all' ? [] : KINDS[filter].types;
/* a result: a photo when they have one, then name, place, rating, what they make, minimum order, why shown, and the actions */
function card({ m, moq, fit, kind = filter, via }) {
  listed.set(m.id, { m, moq });
  const photos = rankedPhotos(m, kind), types = typesOf(m, { types: kind === 'all' ? [] : KINDS[kind].types });
  // the card says what matches the brief; what a maker does not state is read on the profile
  const why = via?.length ? `Found for: ${via.join(' and ')}` : fit?.hits.length ? `${need.pouch ? 'Matches your pouch' : 'Matches your box'}: ${fit.hits.join(', ')}` : '';
  // a row of what the listing gives: rating, minimum order, standard certificates. A cell appears only when it has a value
  const certs = [...new Set((m.certs || m.details?.certs || []).map(c => c.match(STD_CERT)?.[1].toUpperCase()).filter(Boolean))];
  // what the listing states, in the order a buyer reads it: rating, minimum order, staff, capacity, certificates
  const d = m.details || {};
  const kpis = [
    m.rating ? ['Rating', `★ ${m.rating}`, m.reviews ? `${fmt(m.reviews)} reviews` : ''] : null,
    moq ? ['Min order', `${fmt(moq.v)} ${moq.v === 1 ? 'piece' : 'pieces'}`, moq.stated ? '' : 'est.'] : null,
    d.staff ? ['Staff', d.staff, ''] : null,
    d.capacity ? ['Capacity', d.capacity, ''] : null,
    certs.length ? ['Certified', certs.join(' · '), ''] : null,
  ].filter(Boolean);
  const about = cardAbout(d.about);
  const served = (m.clients || []).filter(Boolean);
  // two or more photos of their work make a strip of three; one photo fills the frame
  const media = photos.length >= 2 ? `<div class="strip">${photos.slice(0, 3).map(q => pic(q)).join('')}</div>` : photos.length ? pic(photos[0], 'cover') : '';
  return `<li>${media}
    <div class="cbody">
      <div class="ctop"><div><b>${nameLink(m)}</b><span class="sub">${esc([m.area, m.city].filter(Boolean).join(' · '))}</span></div></div>
      ${kpis.length ? `<dl class="kpis n${kpis.length}">${kpis.map(([l, v, n]) => `<div><dt>${l}</dt><dd>${esc(v)}${n ? ` <i>${esc(n)}</i>` : ''}</dd></div>`).join('')}</dl>` : ''}
      ${types.length ? `<div class="cats">${types.slice(0, SHOWN).map(t => `<span>${MAKES(t)}</span>`).join('')}${types.length > SHOWN ? `<span>+${types.length - SHOWN}</span>` : ''}</div>` : ''}
      ${about ? `<p class="about">${esc(about)}</p>` : ''}
      ${served.length ? `<p class="served"><b>Brands served:</b> ${esc(served.slice(0, 4).join(', '))}${served.length > 4 ? ` +${served.length - 4} more` : ''}</p>` : ''}
      ${m.praise ? `<p class="praise"><b>Buyers praise:</b> ${esc(m.praise)}</p>` : ''}
      ${m.warns.length ? `<p class="warn">Buyer reviews warn: ${esc(m.warns.join(', ').toLowerCase())}</p>` : ''}
      ${why ? `<p class="why">${esc(why)}</p>` : ''}
    </div>
    <div class="card-acts">${contact(m, 'sm')}<div class="row2"><button type="button" class="btn sm${m.whatsapp ? ' ghost' : ''}" data-act="profile" data-v="${m.id}">Profile</button>${compareBtn(m)}</div></div></li>`;
}
/* the first sentence or two of what they say about themselves, cut at a word */
const cardAbout = t => {
  const s = cleanAbout(t).replace(/\s+/g, ' ').trim();                 // the same cleaning as the profile
  if (!s) return '';
  if (s.length <= 220) return s;
  const cut = s.slice(0, 220), end = cut.lastIndexOf('. ');
  return end > 80 ? cut.slice(0, end + 1) : cut.replace(/\s+\S*$/, '') + '…';
};
const STD_CERT = /\b(ISO|FSC|FSSAI|BRC|SEDEX|BIS|GMP|Halal)\b/i;
const pic = (p, cls = '') => `<a class="${cls}" href="${esc(p.url)}" target="_blank" rel="noopener" title="${esc(p.shows)}"><img src="${esc(large(p) || p.small || p.url)}" alt="${esc(p.shows)}" loading="lazy" decoding="async" referrerpolicy="no-referrer"></a>`;
/* on the home screen a maker is one large photo of a box, two lines and the buttons; the rest is in the profile.
   The photo is a box before it's their stock, machines or building; then one that stays sharp at this size; then one of
   the kind picked */
const PREMISES = /machine|building|corrugat(?:or|ion line|ion machine)|printer-slotter|platen|signboard|shop floor|print floor|sample-cutting|paper reels|in their (?:plant|shed)/i;
const STOCK = /stacks? of flat|stacked|on their floor|factory floor|in their (?:store|factory)/i;
const OF_KIND = { rigid: /rigid|magnetic|drawer/i, corrugated: /corrugat|mailer|shipping|kraft/i, carton: /(?<!shipping )carton/i };
const large = p => /=w320-h320-c$/.test(p.small || '') ? p.small.replace(/=w320-h320-c$/, '=w720-h360-c-rw-l70')
  : /\.(?:jpe?g|webp)(?:$|\?)/i.test(p.url) ? p.url : '';            // a maker's own PNG can weigh megabytes
/* a maker's photos, best first */
function rankedPhotos(m, kind) {
  const rank = p => (PREMISES.test(p.shows) ? 8 : STOCK.test(p.shows) ? 4 : 0) + (large(p) ? 0 : 2) + (OF_KIND[kind]?.test(p.shows) === false ? 1 : 0);
  return [...m.photos || []].sort((a, b) => rank(a) - rank(b));
}
function leadPhoto(m, kind) { return rankedPhotos(m, kind)[0]; }
function peekCard({ m, moq }) { return card({ m, moq, kind: peek }); }
let cityFilter = '';                                  // one city at a time, or every city ('')
const CITIES = ['Bengaluru', 'Mumbai', 'Delhi NCR'];
const fitting = kind => findMakers(kind === 'all' ? EVERY : KINDS[kind].types, new Map(), turn);
const wordFor = kind => kind === 'all' ? 'box' : kind === 'carton' ? 'mono carton' : `${KINDS[kind].label.toLowerCase()} box`;
const areaNow = () => cityFilter ? `in ${cityFilter}` : AREA;
const named = (kind, n) => need.pouch ? `${n} pouch manufacturer${n === 1 ? '' : 's'} ${areaNow()}`
  : `${n} ${wordFor(kind)} manufacturer${n === 1 ? '' : 's'} ${areaNow()}`;
/* the evidence a listing gives for these keys: 2 = stated, 1 = likely (from their site or what they list), 0 = none */
function evidence(m, keys, families) {
  let best = 0;
  for (const f of families) for (const k of keys) {
    if (m.caps?.Y?.includes(`${f}.${k}`)) return 2;
    if (m.caps?.M?.includes(`${f}.${k}`)) best = 1;
  }
  return best;
}
/* what this maker's listing says for the box being asked about, and how many points that is */
function fitOf(m, kind) {
  const families = kind === 'all' ? Object.values(FAMILY) : [FAMILY[kind]];
  const hits = [], misses = []; let pts = 0;
  const check = (label, keys, fams = families) => { const s = evidence(m, keys, fams); if (s) { pts += s; hits.push(s === 2 ? label : `${label} (likely)`); } else misses.push(label); };
  const d = DESIGN_KEY[need.design];
  if (d) check(d[2], [d[1]], [d[0]]);
  if (need.print === 'full' || need.print === 'logo') check(need.print === 'full' ? 'full-colour print' : 'logo print', PRINT_KEYS);
  if (FINISH_KEYS[need.finish]) check(FINISH_WORDS[need.finish], FINISH_KEYS[need.finish]);
  for (const x of need.extras) if (FINISH_KEYS[x]) check(FINISH_WORDS[x], FINISH_KEYS[x]);
  if (need.ply && families.includes('corrugated')) check(`${need.ply}-ply`, [`ply_${need.ply}`], ['corrugated']);
  if (need.city && m.city === need.city) { pts += 1; hits.push(`in ${need.city}`); }
  if (need.pouch) {
    const w = need.pouch;
    if (/zip|resealab/.test(w)) check('zipper', ['zipper'], ['pouch']);
    if (/matt?e/.test(w)) check('matte finish', ['matte_gloss'], ['pouch']);
    if (/stand-?up|doypack|doy pack/.test(w)) check('stand-up', ['stand_up'], ['pouch']);
    if (/spout/.test(w)) check('spout', ['spout'], ['pouch']);
    if (/flat-?bottom|box pouch|gusset/.test(w)) check('flat-bottom', ['flat_bottom'], ['pouch']);
    if (/foil|barrier/.test(w)) check('foil barrier', ['alu_foil', 'high_barrier'], ['pouch']);
  }
  return { pts, hits, misses };
}
/* why a maker is shown: what their listing says for what was asked, and what it does not say */
function fitLine(fit) {
  const bits = [];
  if (fit.hits.length) bits.push(`${need.pouch ? 'Matches your pouch' : 'Matches your box'}: ${fit.hits.join(', ')}`);
  if (fit.misses.length) bits.push(`Not stated on their listing: ${fit.misses.join(', ')}`);
  return bits.join('. ');
}
/* the list for this kind: a stated minimum above the quantity hides a maker; the rest, the most evidence first, the draw within each */
/* a search that names no box type has no makers to show: the list stays empty instead of an unranked draw */
/* the last thing asked was a message that names no box type; choosing a tab or "show all" is not such a message */
const nameless = () => { const last = turns.filter(t => !t.busy).at(-1); return !!last && !last.quick && !need.made && !need.design && !need.pouch; };
/* every maker with a pouch capability on its listing, whatever box types it makes */
const pouchRows = () => every().filter(m => [...(m.caps?.Y || []), ...(m.caps?.M || [])].some(k => k.startsWith('pouch.')))
  .map(m => ({ m, moq: m.moq || null })).sort((a, b) => turn(a.m.id) - turn(b.m.id));
/* how close each maker is to the brief, from the server's embeddings: the order of the list once it arrives */
let seeking = '';                                               // the words being looked up now
let semantic = null;                                            // { key: the brief it was scored for, scores: {id: similarity} }
let semanticQ = null;                                           // closest makers: { key, byQuery: {query: {id: similarity}} }, one retrieval per query
let pickedQ = null;                                             // the queries the brand has chosen to see; null means every query
/* the last message, when it has words the page cannot place (“cosmetics”) and no box type */
/* a message with no box type that the rules cannot place: an unknown word, or a generic box for something unnamed (“box for oil”);
   bottles, jars, labels and the like keep their own reply */
const lastTyped = () => { const t = turns.filter(t => !t.busy).at(-1); return t && t.hit === false && (unknownWord(t.you) || (t.what && !NOT_BOX.test(t.you))) ? t : null; };
const wordsOnly = () => !!lastTyped() && nameless();
/* the makers closest to those words, best first: those within CLOSE of the best score (scores bunch together, so the
   margin, not a fixed count or score, decides how many), at most 12 */
const CLOSE = 0.05;
const picked = () => { const all = searchTexts(); return pickedQ ? all.filter(q => pickedQ.includes(q)) : all; };
/* the closest makers for the picked queries: each query keeps the makers within CLOSE of its own best score (at most 12),
   a maker found by several queries appears once, with every query that found it */
function closestRows(anyCity, qs = picked()) {
  if (!wordsOnly() || !semanticQ || semanticQ.key !== briefText()) return [];
  const pool = every().filter(m => anyCity || !cityFilter || m.city === cityFilter), rows = new Map();
  for (const q of qs) {
    const sc = semanticQ.byQuery[q] || {};
    const cand = pool.filter(m => sc[m.id] !== undefined).sort((a, b) => sc[b.id] - sc[a.id]);
    if (!cand.length) continue;
    const best = sc[cand[0].id];
    for (const m of cand.filter(m => sc[m.id] >= best - CLOSE).slice(0, 12)) {
      const row = rows.get(m.id) || { m, moq: m.moq || null, fit: fitOf(m, 'all'), via: [], score: -Infinity };
      row.via.push(q); row.score = Math.max(row.score, sc[m.id]); row.rank = Math.min(row.rank ?? Infinity, searchTexts().indexOf(q)); rows.set(m.id, row);
    }
  }
  return [...rows.values()].sort((a, b) => a.rank - b.rank || b.score - a.score);       // the likeliest query's makers first
}
/* debugging: the exact text sent to the retrieval layer for the closest makers */
/* the short queries searched for the closest makers: one per kind that fits or is possible, each searched on its own */
const searchTexts = () => { const t = lastTyped(); return t.understood?.queries?.length ? t.understood.queries : [t.you]; };
const drawQueries = () => {
  const el = $('queries');
  if (!el) return;
  const qs = wordsOnly() && semanticQ && semanticQ.key === briefText() ? searchTexts() : [];
  el.innerHTML = qs.length > 1 ? qs.map(q => `<button type="button" data-act="query" data-v="${esc(q)}" aria-pressed="${picked().includes(q)}">${esc(q)} <span>${closestRows(true, [q]).length}</span></button>`).join('') : '';
};
const DEBUG = new URLSearchParams(location.search).has('debug');   // the internal lines show only with ?debug=1
const debugQuery = () => wordsOnly() ? `<p class="muted debug">Searched: ${searchTexts().map(q => `“${esc(q)}”`).join(', ')}</p>` : '';
function briefText() {
  if (wordsOnly()) return searchTexts().join('; ');             // the short queries, as the AI wrote them for makers
  const d = ready?.designs.find(x => x.code === need.design);
  const said = turns.map(t => t.you).filter(Boolean).join('. ');
  return [need.pouch ? 'Pouches' : need.made && KINDS[need.made].label, d?.name, +need.qty >= 1 && `${fmt(+need.qty)} pieces`,
    sizeOk() && `${need.size.join(' x ')} ${need.unit} inside`, need.print && PRINTS[need.print],
    need.made === 'rigid' && need.wrap && WRAP_LABEL[need.wrap], need.city, said].filter(Boolean).join('. ');
}
/* no box type, but words: the AI says what they mean, then every maker is scored against that */
async function rankClosest() {
  const t = lastTyped();
  if (!t) return;
  if (!t.understood) {
    seeking = t.you; draw();
    const u = await understandText({ text: t.you }).catch(() => null);
    if (lastTyped() !== t) return;                               // they moved on meanwhile
    t.understood = u?.understanding || {};                       // {} when the AI is off: the reply keeps their words
    seeking = ''; draw();
  }
  const key = briefText(), ids = every().map(m => m.id), qs = searchTexts();
  seeking = key; draw();
  const parts = await Promise.all(qs.map(text => rankBrief({ text, ids }).catch(() => null)));   // one retrieval per query
  if (key !== briefText()) return;
  const byQuery = {};
  qs.forEach((q, k) => { byQuery[q] = parts[k]?.scores || {}; });
  if (!semanticQ || semanticQ.key !== key) pickedQ = null;      // a new brief starts with every query shown
  semanticQ = { key, byQuery };
  seeking = ''; draw();
}
async function rankByBrief() {
  if (nameless()) return wordsOnly() ? rankClosest() : undefined;
  const key = briefText(), ids = matching(filter).slice(0, 400).map(x => x.m.id);
  if (!key || !ids.length) return;
  const r = await rankBrief({ text: key, ids }).catch(() => null);
  if (!r?.scores || key !== briefText()) return;                // off, failed, or the brief changed meanwhile: keep the rules order
  semantic = { key, scores: r.scores };
  drawList();
}
function matching(kind, anyCity = false) {
  if (nameless()) return closestRows(anyCity);
  const qty = +need.qty, scores = semantic && semantic.key === briefText() ? semantic.scores : null;
  return (need.pouch ? pouchRows() : fitting(kind)).filter(({ m }) => anyCity || !cityFilter || m.city === cityFilter).filter(({ moq }) => !(moq?.stated && qty >= 1 && moq.v > qty))
    .map(row => ({ ...row, fit: fitOf(row.m, kind) })).sort((a, b) => {
      const x = scores?.[a.m.id], y = scores?.[b.m.id];
      if (x !== undefined || y !== undefined) return x === undefined ? 1 : y === undefined ? -1 : y - x;
      return b.fit.pts - a.fit.pts;
    });
}
function drawCities(kind) {
  const el = $('cities');
  if (!el) return;
  const all = matching(kind, true);
  el.innerHTML = [['', 'All cities', all.length], ...CITIES.map(c => [c, c, all.filter(({ m }) => m.city === c).length])]
    .map(([v, label, n]) => `<button type="button" data-act="city" data-v="${esc(v)}" aria-pressed="${cityFilter === v}">${esc(label)} <span>${n}</span></button>`).join('');
}
function drawList() {
  if (!$('list')) return;
  if (filter !== 'all' && !KINDS[filter]) filter = 'all';      // a saved task with a kind we no longer list shows every maker
  const words = find.trim().toLowerCase();
  drawQueries();
  drawCities(filter);
  const fits = matching(filter).filter(({ m }) => !words || `${m.name} ${m.area} ${m.city || ''}`.toLowerCase().includes(words));
  // with a quantity, say how many of all the makers for this box can take it (the menu counts all of them)
  const total = !nameless() && filter !== 'all' && !need.pouch && +need.qty >= 1 && !words && !cityFilter ? fitting(filter).length : 0;
  $('count').textContent = fits.length ? (nameless() ? `${fits.length} closest makers`
    : total > fits.length ? `${fits.length} of ${total} ${wordFor(filter)} makers can take ${fmt(+need.qty)} pieces ${areaNow()}` : named(filter, fits.length))
    : nameless() ? 'Name a box type, like “mailer” or “tuck-end carton”, to see makers.' : 'No manufacturer by that name or area.';
  // one listing that cannot be drawn leaves itself out; the others still show
  $('list').innerHTML = fits.slice(0, shown).map(x => { try { return card(x); } catch (e) { console.error('maker card', e); return ''; } }).join('');
  $('more').innerHTML = fits.length > shown ? `<button type="button" class="pill" data-act="more">View more manufacturers ›</button>` : '';
  drawCompare();
  if (fits.length && !words && !told.has(filter)) {                 // for the admin page: listed once a visit
    told.add(filter);
    track('find_shown', { ids: fits.map(f => f.m.id), quoting: [], box_no: filter, box: filter === 'all' ? '' : KINDS[filter].label });
  }
}

/* the profile: a header with the decision facts, then only the sections the listing actually supports.
   Nothing is shown under a heading unless the data has something to say there. */
const cleanAbout = t => {
  const parts = String(t || '').split(' | ').map(x => x.trim().replace(/^(yes|no)[.!]\s*/i, '')).filter(x => x.split(/\s+/).length >= 4);
  return [...new Set(parts)].join(' ').replace(/[\s/,;:&-]+$/, '').replace(/([^.!?])$/, '$1.');
};
const chipsOf = xs => xs.length ? `<div class="chips">${xs.map(x => `<span>${esc(x)}</span>`).join('')}</div>` : '';
const sectionOf = (title, inner) => inner ? `<section class="psec"><h3>${esc(title)}</h3>${inner}</section>` : '';
const factsOf = pairs => { const ok = pairs.filter(([, v]) => v); return ok.length ? `<dl class="facts">${ok.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>` : ''; };

function heroOf(m, moq) {
  const meta = [m.city || m.area, m.since && `Since ${m.since}`, m.rating && `★ ${m.rating}${m.reviews ? ` · ${fmt(m.reviews)} reviews` : ''}`].filter(Boolean);
  const types = Object.keys(m.types || {}).map(MAKES);
  return `<div class="phero">
    <span class="logo" aria-hidden="true">${esc(initials(m.name))}</span>
    <div class="phero-main"><h2>${nameLink(m)}</h2>${meta.length ? `<p class="sub">${meta.map(esc).join(' · ')}</p>` : ''}${chipsOf(types)}</div>
    <div class="phero-acts">${compareBtn(m)}${contact(m)}${m.website ? `<a class="btn sm ghost" ${contactTag(m, 'website')} href="${esc(m.website)}">Website ↗</a>` : ''}${portfolioLink(m)}<button type="button" class="btn sm ghost" data-act="copyLink" data-v="${m.id}">Copy profile link</button></div>
  </div>`;
}

/* a photo goes under a product when its description names that product; the rest stay in the gallery.
   Words that every product shares (box, carton, print…) do not count, so a photo must show the thing itself */
const GENERIC_WORDS = /^(box|carton|print\w*|paper|pack|packag\w*|custom|luxury|mono|board|sheet|corrugat\w*|universal|product|material|plain|brown|flute|design|with|from|and|for|the|cardboard|kraft|shipper|ventilated|gift|style|type|size|partit\w*|insert\w*|fitment\w*|compartment\w*|lid|base|tray\w*)$/;
const stemsOf = x => [...new Set((String(x).toLowerCase().match(/[a-z]{4,}/g) || []).map(w => w.replace(/(es|s)$/, '')))].filter(w => w.length >= 4 && !GENERIC_WORDS.test(w));
function productPhotos(m) {
  const products = (m.details?.products || []).filter(Boolean);
  const groups = new Map(products.map(x => [x, []]));
  const rest = [];
  for (const p of m.photos || []) {
    const shows = String(p.shows || '').toLowerCase();
    const to = products.find(x => stemsOf(x).some(st => shows.includes(st)));
    if (to) groups.get(to).push(p); else rest.push(p);
  }
  return { groups: [...groups].filter(([, ps]) => ps.length), rest };
}
function productsOf(m) {
  const d = m.details || {}, names = (d.products || []).filter(Boolean), { groups } = productPhotos(m);
  if (!names.length) return '';
  return `${chipsOf(names)}${groups.length ? `<div class="pgrid">${groups.flatMap(([, ps]) => ps.map(p => `<figure><a href="${esc(p.url)}" target="_blank" rel="noopener" title="${esc(p.shows)}"><img src="${esc(large(p) || p.small || p.url)}" alt="${esc(p.shows)}" loading="lazy" decoding="async" referrerpolicy="no-referrer"></a><figcaption>${esc(p.shows || name)}</figcaption></figure>`)).join('')}</div>` : ''}`;
}
function profileBody(m, moq) {
  const d = m.details || {};
  const q = moq || m.moq;
  const list = xs => (xs || []).filter(Boolean);
  // ply and flute: one union of what the research read and what the capability list names, shown once in Specifications
  const isPlyOrFlute = x => /^(ply count|flute type)\b/i.test(x);
  const valueOf = x => x.slice(x.indexOf(':') + 1);
  const capItems = Object.values(d.making || {}).flatMap(aspects => Object.values(aspects).flat());
  const plies = [...new Set([...String(d.ply || '').match(/\d+/g) || [], ...capItems.filter(x => /^ply count/i.test(x)).flatMap(x => valueOf(x).match(/\d+/g) || [])])].sort((x, y) => x - y);
  const flutes = [...new Set([...String(d.flute || '').match(/\b[A-F]\b/g) || [], ...capItems.filter(x => /^flute type/i.test(x)).flatMap(x => valueOf(x).match(/\b[A-F]\b/g) || [])])].sort();
  const dropPlyFlute = (aspect, xs) => (plies.length || flutes.length) ? xs.filter(x => !isPlyOrFlute(x)) : xs;
  const caps = Object.entries(d.making || {}).map(([fam, aspects]) => {
    const rows = Object.entries(aspects).map(([a, xs]) => [a, dropPlyFlute(a, xs || [])]).filter(([, xs]) => xs.length).map(([a, xs]) => `<div><dt>${esc(a)}</dt><dd>${xs.map(x => {
      const i = x.indexOf(':');
      return i > 0 && i < 40 ? `<span><small>${esc(x.slice(0, i).trim())}</small>${esc(x.slice(i + 1).trim())}</span>` : `<span>${esc(x)}</span>`;
    }).join('')}</dd></div>`).join('');
    return rows ? `<div class="capfam"><h4>${esc(fam)}</h4><dl class="caps">${rows}</dl></div>` : '';
  }).filter(Boolean).join('');
  const about = cleanAbout(d.about);
  const equipment = [list(m.machines || d.machines).length && `<div class="row"><dt>Machines</dt><dd>${chipsOf(list(m.machines || d.machines))}</dd></div>`,
    list(d.finishes).length && `<div class="row"><dt>Finishes</dt><dd>${chipsOf(list(d.finishes))}</dd></div>`].filter(Boolean).join('');
  const none = t => !t || /^none\b/i.test(String(t).trim());
  const feedback = [!none(m.praise) && `<div class="row"><dt>Praised for</dt><dd>${esc(m.praise)}</dd></div>`,
    !none(m.complaints) && `<div class="row"><dt>Complaints</dt><dd>${esc(m.complaints)}</dd></div>`,
    m.warns?.length && `<div class="row"><dt>Watch for</dt><dd>${chipsOf(m.warns)}</dd></div>`].filter(Boolean).join('');
  return [
    factsOf([['Minimum order', q?.v != null ? `${fmt(q.v)} ${q.v === 1 ? 'piece' : 'pieces'}${q.stated ? '' : ' (estimated)'}` : ''], ['Turnaround', d.turnaround], ['Staff', d.staff],
      ['Delivery', m.delivery], ['Samples', m.samples], ['Design', m.design]]),
    sectionOf('About', about ? `<p class="about">${esc(about)}</p>` : ''),
    sectionOf('Capabilities', caps ? `<div class="capgrid">${caps}</div>` : ''),
    sectionOf('Products', productsOf(m)),
    sectionOf('Equipment', equipment ? `<div class="rows">${equipment}</div>` : ''),
    sectionOf('Certifications', chipsOf(list(m.certs || d.certs))),
    sectionOf('Services', chipsOf(list(d.services))),
    sectionOf('Specifications', factsOf([['GSM', d.gsm], ['Ply', plies.join(', ')], ['Flute', flutes.join(', ')], ['Colours', d.colours], ['Capacity', d.capacity]])),
    sectionOf('Buyer feedback', feedback ? `<div class="rows">${feedback}</div>` : ''),
    `<p class="src">From their website and public listings. Not checked on a visit.</p>`,
  ].join('');
}

/* ---------- compare: up to four makers side by side, from the list ---------- */
const compareBtn = m => `<button type="button" class="btn sm ghost" data-act="compare" data-v="${m.id}" aria-pressed="${compare.includes(m.id)}">${compare.includes(m.id) ? '✓ Added' : '+ Compare'}</button>`;
function toggleCompare(v) {
  const id = +v;
  compare = compare.includes(id) ? compare.filter(x => x !== id) : [...compare, id].slice(-4);
  kept('suppliers.compare', compare);
  drawCompare(); drawList();
  if ($('compare').open) compare.length < 2 ? $('compare').close() : showCompare();
}
function drawCompare() {
  const bar = $('cmpbar');
  if (!bar) return;
  bar.hidden = compare.length === 0;
  $('cmpcount').textContent = `${compare.length} maker${compare.length === 1 ? '' : 's'} to compare`;
  $('cmpgo').disabled = compare.length < 2;
}
function showCompare() {
  const rows = compare.map(id => listed.get(id)?.m || maker(id)).filter(Boolean);
  if (rows.length < 2) return toast('Add at least two makers to compare');
  const hasPouch = m => Object.keys(m.caps || {}).length && [...(m.caps.Y || []), ...(m.caps.M || [])].some(k => k.startsWith('pouch.'));
  const moqOf = m => { const f = listed.get(m.id)?.moq || m.moq; return f?.v != null ? `${fmt(f.v)} ${f.v === 1 ? 'piece' : 'pieces'}${f.stated ? '' : ' (est.)'}` : 'Not stated'; };
  const lines = [
    ['Area', m => [m.city, m.area].filter(Boolean).join(' · ') || '—'],
    ['Makes', m => Object.keys(m.types).map(MAKES).join(', ') || (hasPouch(m) ? 'Pouches' : '—')],
    ['Why shown', m => fitLine(fitOf(m, filter)) || '—'],
    ['Min order', moqOf],
    ['Lead time', m => days(m.lead)],
    ['Samples', m => m.samples || m.details?.samples || '—'],
    ['Design help', m => m.design || '—'],
    ['Delivery', m => m.delivery || '—'],
    ['Certificates', m => (m.certs || m.details?.certs || []).join(', ') || '—'],
    ['Machines', m => (m.machines || m.details?.machines || []).slice(0, 5).join(' · ') || '—'],
    ['Since', m => m.since || '—'],
    ['Google rating', m => m.rating ? `${m.rating}/5 (${fmt(m.reviews)})` : '—'],
  ];
  const head = rows.map(m => `<th scope="col"><b>${nameLink(m)}</b></th>`).join('');
  const empty = v => !v || v === '—' || v === 'Not stated' || v === 'Ask';
  const body = lines.map(([k, f]) => [k, rows.map(f)]).filter(([, vs]) => vs.some(v => !empty(v)))
    .map(([k, vs]) => `<tr><th scope="row">${k}</th>${vs.map(v => `<td>${esc(v)}</td>`).join('')}</tr>`).join('');
  const acts = rows.map(m => `<td><div class="mk-acts"><button type="button" class="btn sm ghost" data-act="profile" data-v="${m.id}">Profile</button>${contact(m)}<button type="button" class="btn sm ghost" data-act="compare" data-v="${m.id}">Remove</button></div></td>`).join('');
  $('compare').innerHTML = `<div class="cmp-wrap"><button type="button" class="prof-x" data-act="closeCompare" aria-label="Close">✕</button>
    <h2>Compare ${rows.length} makers</h2>
    <div class="cmp-scroll"><table class="cmp"><thead><tr><td></td>${head}</tr></thead><tbody>${body}<tr><th scope="row"></th>${acts}</tr></tbody></table></div>
    <p class="small muted">From their website and listings. Not checked on a visit.</p></div>`;
  if (!$('compare').open) $('compare').showModal();
}
/* every maker has a link to its profile: /suppliers/?maker=<name and city>; the link opens that profile */
const slugOf = m => `${m.name} ${m.city}`.normalize('NFKD').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const linkOf = m => `${location.origin}/suppliers/?maker=${slugOf(m)}`;
function setMakerParam(m) {
  const u = new URL(location.href);
  if (m) u.searchParams.set('maker', slugOf(m)); else u.searchParams.delete('maker');
  history.replaceState(null, '', u);
}
async function copyLink(m) {
  const url = linkOf(m);
  try { await navigator.clipboard.writeText(url); toast('Profile link copied'); }
  catch { toast(url); }
}
function showProfile(id) {
  const { m, moq } = listed.get(id) || { m: maker(id), moq: null };
  const box = $('profile');
  box.onscroll = () => box.querySelector('.prof-top')?.classList.toggle('on', box.scrollTop > 180);
  box.innerHTML = `<div class="makers"><div class="prof"><button type="button" class="prof-x" data-act="closeProfile" aria-label="Close">✕</button>
    <div class="prof-top"><b>${esc(m.name)}</b>${compareBtn(m)}<button type="button" class="prof-x" data-act="closeProfile" aria-label="Close">✕</button></div>
    ${heroOf(m, moq)}
    ${productPhotos(m).rest.length ? shotsOf({ ...m, photos: productPhotos(m).rest }) : ''}
    ${profileBody(m, moq)}</div></div>`;
  box.showModal(); box.scrollTop = 0;
  setMakerParam(m);
}

/* ---------- what they typed or attached ---------- */
const materialsOf = code => Object.keys(KINDS).filter(k => ready.options.materials[k]?.designs.includes(code));
/* a design that is only made one way says what it is made of */
const materialFor = code => { const all = materialsOf(code); return all.length === 1 ? all[0] : /^0[2-4]/.test(code) && all.includes('corrugated') ? 'corrugated' : null; };
const trim = v => String(Math.round(v * 100) / 100);
/* set what a message or file says as theirs; returns it in words, so they can see what was read */
function take(got, unit) {
  const said = [];
  const design = ready.designs.find(d => d.code === got.design && d.family !== 'insert');
  const made = got.material || (design && materialFor(design.code));
  if (made && made !== need.made) { need.made = made; need.design = null; }
  const kept = design && (!need.made || materialsOf(design.code).includes(need.made));
  if (made && !(kept && design.name.toLowerCase().includes(KINDS[made].label.toLowerCase()))) said.push(KINDS[made].label);
  if (kept) { need.design = design.code; said.push(design.name); }
  if (got.city) { need.city = got.city === 'Delhi' ? 'Delhi NCR' : got.city; cityFilter = need.city; said.push(need.city); }
  if (got.quantity) { need.qty = String(got.quantity); said.push(`${fmt(got.quantity)} pieces`); }
  if (got.inner_dims) {
    need.unit = got.unit || unit;
    need.size = got.inner_dims.map(v => trim(v / UNITS[need.unit]));
    said.push(`${need.size.join(' × ')} ${need.unit} inside`);
  }
  if (got.print_look) { need.print = got.print_look; said.push(PRINTS[got.print_look]); }
  if (got.ply && [3, 5, 7].includes(got.ply)) { need.ply = String(got.ply); said.push(`${got.ply}-ply`); }
  if (got.finish && ready.options.finishes.includes(got.finish) && got.finish !== 'none') { need.finish = got.finish; said.push(ready.E.finish[got.finish]); }
  for (const [k, words] of [['extras', EXTRAS], ['features', FEATURES]]) if (got[k]?.length) {
    need[k] = [...new Set([...need[k], ...got[k]])]; said.push(...got[k].map(x => words[x]));
  }
  if (got.usage && USED[got.usage]) { need.usage = got.usage; said.push(USED[got.usage]); }
  return said;
}
/* the fields a file gives, as /find/ takes them */
function fromFile(r) {
  const design = ready.designs.some(d => d.code === r.design) ? r.design : null;
  const material = r.material && ready.options.materials[r.material] && (!design || materialsOf(design).includes(r.material)) ? r.material : null;
  const size = r.size_mm?.every(v => v >= 10 && v <= 1500) ? r.size_mm : null, look = lookIn(r.print);
  return { ...(design && { design }), ...(material && { material }), ...(size && { inner_dims: size }), ...(look && { print_look: look }),
    ...(r.quantity && { quantity: r.quantity }), ...fileFields(r, material, ready.options) };
}
/* what the AI read, as the page takes it: the box in words first, then the fields it set */
const readAs = (read, unit) => take(fromFile(read), unit);
async function hear(text, list) {
  text = text.trim();
  if (reading || (!text && !list)) return;
  if (list && list.length > MAX_FILES) return toast(`Up to ${MAX_FILES} files`);
  const turn_ = { you: list ? list.map(f => f.name).join(', ') : text, busy: true, said: [], failed: '' };
  const at = visit;
  reading = true;
  push(turn_);
  track('find_click', list ? { act: 'upload', v: [...new Set(list.map(f => f.type === 'application/pdf' ? 'PDF' : f.type.split('/')[0]))].join(', ') } : { act: 'message' });
  try {
    await studio();
    if (list) {
      files = list;                                        // they go to the maker with the box
      const sent = [];
      for (const f of list) sent.push(await prepare(f));
      const r = await readFiles(sent);
      if (!r.read) {
        turn_.failed = r.why === 'off' ? 'I can’t read files right now. They’ll still go to the maker.' : 'I couldn’t read these files. They’ll still go to the maker.';
        // the file names still say what the box is (rigid-box-dieline.png): read them with the rules, but not their numbers (IMG_2231 is a camera number)
        const label = list.map(f => f.name.replace(/\.[a-z0-9]+$/i, '').replace(/[-_.]+/g, ' ')).join(' ');
        const named = parseText(label), kept = { material: named.material, design: named.design, ply: named.ply };
        const kindWord = Object.keys(KIND_WORDS).find(x => KIND_WORDS[x].test(label));
        if (kindWord && !kept.material) kept.material = kindWord;
        if (ready && (kept.material || kept.design)) turn_.said = take(kept, 'cm');
      }
      else if (at === visit) { turn_.said = readAs(r.read, 'mm'); turn_.what = r.read.what || null; }
    } else {
      // the same AI reads a typed message as it reads files; with the AI off, the rules read it
      const r = await readText(text);
      if (r.read) { if (at === visit) { turn_.said = readAs(r.read, 'cm'); turn_.what = r.read.what || null; } }
      else turn_.said = take(parseText(text), 'cm');
      if (r.read && at === visit) turn_.said = [...new Set([...turn_.said, ...take(parseText(text), 'cm')])];   // the rules also catch a count or kind the AI leaves out
    }
  } catch (e) {
    turn_.failed = e.message || 'Something went wrong. Try again.';
    if (!list && at === visit && ready) { turn_.said = take(parseText(text), 'cm'); if (turn_.said.length) turn_.failed = ''; }   // the rules still read the message when the AI cannot
  }
  if (at !== visit) return;                                // they moved to another task meanwhile
  turn_.busy = false; reading = false;
  if (at === visit && !list) {                                 // words that name a kind or a city count, even when the reader missed them
    const exactK = Object.keys(KIND_WORDS).find(x => KIND_WORDS[x].test(text));
    const fk = exactK ? null : fuzzyOf(text, KIND_TERMS);
    const k = exactK || fk?.key;
    if (fk && !fk.exact) turn_.typo = `Read “${fk.word}” as ${KINDS[k].label.toLowerCase()} boxes.`;
    const wx = !NOT_CONTAINER.test(text) && WRAP_WORDS.find(([r]) => r.test(text));
    const wr = wx ? { key: wx[1], exact: true } : fuzzyOf(text, WRAP_TERMS);
    if (wr) {
      need.wrap = wr.key;
      if (wr.exact === false) turn_.typo = `${turn_.typo ? turn_.typo + ' ' : ''}Read “${wr.word}” as ${WRAP_LABEL[wr.key].toLowerCase()}.`;
    }
    if (k && k !== need.made && !POUCH.test(text)) { need.made = k; need.design = null; }
    if (k && !POUCH.test(text) && !turn_.said.some(x => x.toLowerCase().includes(KINDS[k].label.toLowerCase()))) turn_.said.push(KINDS[k].label);
    if (wr && (!need.made || need.made === 'rigid') && !turn_.said.includes(WRAP_LABEL[wr.key])) turn_.said.push(WRAP_LABEL[wr.key]);   // a wrap is only for rigid boxes
    turn_.wrapKept = !!wr && !!need.made && need.made !== 'rigid';   // kept for when they pick rigid
    if (POUCH.test(text) && !turn_.said.includes('Pouches')) turn_.said.push('Pouches');
    const c = Object.keys(CITY_WORDS).filter(x => CITY_WORDS[x].test(text));
    const fc = c.length ? null : cityTypo(text);
    if (fc) turn_.typo = `${turn_.typo ? turn_.typo + ' ' : ''}Read “${fc.word}” as ${fc.key}.`;
    if (c.length === 1 || fc) { const city = c.length ? c[0] : fc.key; cityFilter = city; if (!turn_.said.includes(city)) turn_.said.push(city); }
    turn_.hit = !!(exactK || fk || wr || c.length || fc || POUCH.test(text));   // the message named a kind, wrap, city or pouch
  }
  if (need.made) filter = need.made;
  const said_ = `${text} ${turn_.what || ''}`;
  if (at === visit) need.pouch = POUCH.test(said_) ? said_.toLowerCase() : need.made || need.design ? '' : need.pouch;
  keep(); draw(); toLast();
  rankByBrief();                                               // the list re-orders once the server has scored it
}

/* ---------- tasks: each search, kept on this device ---------- */
function keep() {
  if (!task) return;
  Object.assign(task, { need: structuredClone(need), turns: turns.filter(t => !t.busy), filter, at: Date.now() });
  tasks = [task, ...tasks.filter(t => t.id !== task.id)].slice(0, 12);
  store('suppliers.tasks', tasks);
  kept('suppliers.task', task.id);
}
function push(t) {
  if (!task) task = { id: `${Date.now()}`, title: t.you };
  turns.push(t); if (turns.length > 8) turns.shift();
  shown = 9; find = ''; $('search').value = '';
  keep(); draw(); toLast();
}
const toLast = () => [...$('thread').children].at(-1)?.scrollIntoView({ block: 'start' });
/* leave the task on screen; a reading still under way is dropped */
function leave() {
  turns.forEach(t => { if (t.busy) { t.busy = false; t.failed = 'Stopped.'; } });
  keep();
  visit++; reading = false; files = []; find = ''; shown = 9; $('say').value = $('search').value = '';
  $('app').classList.remove('open');
}
function newTask() {
  leave();
  task = null; turns = []; filter = 'all'; cityFilter = ''; semantic = null; semanticQ = null; pickedQ = null; Object.assign(need, structuredClone(BLANK));
  kept('suppliers.task', null);
  draw(); window.scrollTo(0, 0);
}
function openTask(id) {
  const next = tasks.find(t => t.id === id);
  if (!next) return;
  leave();
  task = next; turns = structuredClone(next.turns || []); filter = next.filter || 'all';
  Object.assign(need, structuredClone(BLANK), next.need);
  kept('suppliers.task', id);
  draw(); toLast();
  if (nameless() && wordsOnly()) rankByBrief();              // a saved lookup that never finished runs again
}

/* ---------- drawing the thread ---------- */
const follow = (act, v, label) => `<button type="button" data-act="${act}" data-v="${v}">${label}</button>`;
function followUps() {
  if (!need.made) return Object.entries(KINDS).map(([k, v]) => follow('filter', k, `It’s a ${wordFor(k)}`)).join('');
  return follow('upload', '', '+ Add a photo or design') + (filter === 'all' ? '' : follow('filter', 'all', 'Show every manufacturer'));
}
const chips = list => list.length ? `<div class="got">${list.map(x => `<span>${esc(x)}</span>`).join('')}</div>` : '';
/* their box as it stands: only what's known */
function known() {
  const finish = [need.finish !== 'none' && ready?.E.finish[need.finish], ...need.extras.map(x => EXTRAS[x]), ...need.features.map(x => FEATURES[x])];
  return chips([need.made && KINDS[need.made].label, ready?.designs.find(d => d.code === need.design)?.name, need.city, +need.qty >= 1 && `${fmt(+need.qty)} ${need.made ? 'boxes' : 'pieces'}`,
    sizeOk() && `${need.size.join(' × ')} ${need.unit} inside`, need.print && PRINTS[need.print], need.made === 'rigid' && need.wrap && WRAP_LABEL[need.wrap], need.made === 'corrugated' && need.ply && `${need.ply}-ply`,
    ...finish, need.usage && USED[need.usage]].filter(Boolean));
}
/* what each box kind is, and what to ask for next; shown under the box's result */
const TALK = {
  pouch: { about: 'Pouches are flexible packs for food, powders and other products, with zip, matte or stand-up options.',
    ahead: 'Next, tell me the size, the print and the quantity.' },
  rigid: { about: 'Rigid boxes are sturdy, lidded boxes for gifts, cosmetics and premium products.',
    ahead: 'Next, tell me the style (magnetic book, drawer, lid and base), the wrap (printed art paper or textured) and the quantity.' },
  corrugated: { about: 'Corrugated boxes are the strong shipping cartons, mailers and e-commerce boxes.',
    ahead: 'Next, tell me the board (3, 5 or 7 ply), the print and the quantity.' },
  carton: { about: 'Mono cartons are printed folding boxes for retail packs, cosmetics and food.',
    ahead: 'Next, tell me the board (duplex or FBB), the finish and the quantity.' },
};
function reply(t, last) {
  if (t.busy) return '<p class="reading">Reading…</p>';
  const nothing = !t.said.length && !t.quick;                // this message added nothing to their box
  const box = last ? known() : '';
  const price = /\b(price|prices|cost|rate|quote|how much)\b/i.test(t.you || '');
  const unlisted = (t.what || NOT_BOX.test(t.you || '')) && !need.made && !need.pouch && !price;      // read as a thing we do not list
  const wrapOnly = !need.made && !!need.wrap && !nothing && !price;   // a wrap with no box yet
  const odd = t.hit === false && !need.made && !need.pouch && !need.wrap && last ? unknownWord(t.you) : '';
  let words = t.failed || (price ? 'Prices come from each maker’s own rate card, so none is shown here. Tap WhatsApp on a maker with your size and quantity to get their quote.'
    : wrapOnly ? 'Wrap noted. Tell me the box first, like “rigid box”, and the wrap will go with it.'
    : unlisted ? `We don’t list makers for that yet. We cover rigid boxes, mono cartons, corrugated boxes and pouches.`
    : t.wrapKept ? 'Wrap is for rigid boxes. I’ve kept it, so say “rigid box” and it goes with it.'
    : odd ? `I didn’t catch “${odd}”. Tell me what it’s made of, how many or the size, like “500 rigid magnetic boxes”.`
    : !nothing ? '' : box || !last ? 'Nothing new in that.'
    : 'Tell me what it’s made of, how many or the size, like “500 rigid magnetic boxes”.');
  if (nothing && box && !need.made && !need.pouch) words += ' Your box so far:';   // or what's listed reads as if it came from this message
  const note = words ? `<p>${esc(words)}</p>` : '';
  const read = (t.what && !/^(the )?(box|boxes|it|this)$/i.test(t.what) ? `<p class="read">Read as “${esc(t.what)}”.</p>` : '') + (t.typo ? `<p class="read">${esc(t.typo)}</p>` : '');   // what the AI made of their message or file
  if (!last) return `${read}${chips(t.said)}${note}`;
  if (wordsOnly() && lastTyped() === t) {                       // their words, which no box type names: what the AI read, then the closest makers
    if (!t.understood) return `${read}<p>Looking for makers close to “${esc(unknownWord(t.you))}”…</p><h2 id="count">&nbsp;</h2>`;
    if (!t.understood.summary && semanticQ?.key === briefText() && Object.keys(semanticQ.byQuery).length)
      return `${read}<p>No box type yet, so these are the makers closest to “${esc(unknownWord(t.you))}”. Name a box type to narrow them.</p>${debugQuery()}<h2 id="count">&nbsp;</h2>`;
    if (t.understood.summary) {                                  // what the box is for, then who we recommend for it
      const ranking = closestRows(true).length ? '' : '<p class="muted next">Ranking the makers now…</p>';
      const why = t.understood.why ? `<p class="muted why">Why: ${esc(t.understood.why)}</p>` : '';
      const NAME = { carton: 'Carton', corrugated: 'Corrugated', rigid: 'Rigid', pouch: 'Pouch' };
      const kinds = (t.understood.box_types || []).filter(b => b.fit !== 'not a typical fit')       // the likeliest first; kinds that do not fit are not shown
        .map(b => `<p class="kind"><strong>${esc(NAME[b.kind] || b.kind)}:</strong> ${esc(b.label)}${b.fit === 'possible' ? ' <span class="muted">(possible)</span>' : ''} — ${esc(b.for)}</p>`).join('');
      const how = kinds || why ? `<details class="how"><summary>How I read this</summary>${kinds}${why}</details>` : '';   // hidden until the brand opens it
      return `${chips(t.said)}<p>${esc(t.understood.summary)}</p>${how}${ranking}${DEBUG ? debugQuery() : ''}<h2 id="count">&nbsp;</h2>`;
    }
  }
  const key = need.pouch ? 'pouch' : need.made;               // a box kind or pouches: say what it is, what the list holds, what to tell us next
  const talk = key && TALK[key];
  if (talk) {
    const n = matching(key === 'pouch' ? 'all' : need.made).length, where = cityFilter || 'Bengaluru, Mumbai and Delhi NCR';
    const label = key === 'pouch' ? 'pouch' : KINDS[need.made].label.toLowerCase();
    const count = n ? `${fmt(n)} makers in ${where} cover ${label} ${key === 'pouch' ? 'packs' : 'boxes'}, so the list below is ranked for your brief.`
      : `No maker in ${where} covers ${label} ${key === 'pouch' ? 'packs' : 'boxes'} at this quantity yet.`;
    return `${read}${chips(t.said.filter(x => key === 'pouch' || x !== KINDS[key].label))}${note}<p>${esc(talk.about)} ${esc(count)}</p><p class="muted next">${esc(talk.ahead)}</p><h2 id="count">&nbsp;</h2>`;
  }
  const next = !need.made ? 'Tap WhatsApp on one and I’ll ask what you need, or tell me what it’s made of.'
    : stillNeeded().length ? 'Tap WhatsApp on one. I’ll ask for the rest there.' : 'Tap WhatsApp on one. Your message is ready.';
  return `${read}${note}${box}<h2 id="count">&nbsp;</h2><p class="muted next">${esc(next)}</p>`;
}
function draw() {
  $('app').dataset.view = turns.length ? 'thread' : 'home';
  $('title').textContent = task && turns.length ? task.title : '';
  $('say').placeholder = turns.length ? 'Ask Snaplogo AI: add size, quantity, print…' : 'Tell us your box, like “500 mailer boxes, full colour”';
  $('say').rows = turns.length && matchMedia('(max-width: 899px)').matches ? 1 : 2;
  $('thread').innerHTML = turns.map((t, i) => {
    const last = i === turns.length - 1;
    return `<div class="turn"><span class="who me">You<i aria-hidden="true">☺</i></span><p class="bubble">${esc(t.you)}</p>
      <div class="said"><span class="who"><i aria-hidden="true">✦</i>Snaplogo AI</span>${reply(t, last)}</div>
      ${last && !t.busy ? `<div class="cities" id="queries"></div><div class="cities" id="cities"></div><ol class="makers cards" id="list"></ol><div class="more-row" id="more"></div><div class="follow">${followUps()}</div>` : ''}</div>`;
  }).join('');
  drawList();
  document.querySelector('#composer .send').disabled = reading;
  drawSide();
  // with a search on screen they're likely to tap WhatsApp: get the box options ready, and name the box type
  if (turns.length && !ready && !loading) studio().then(() => !reading && draw()).catch(() => {});
}
const ago = at => { const min = Math.round((Date.now() - at) / 60000); return min < 1 ? 'now' : min < 60 ? `${min}m` : min < 1440 ? `${Math.round(min / 60)}h` : `${Math.round(min / 1440)}d`; };
function drawSide() {
  document.querySelectorAll('#nav [data-act=filter]').forEach(b => b.setAttribute('aria-current', turns.length > 0 && b.dataset.v === filter));
  const past = (id, rows) => { $(id).previousElementSibling.hidden = !rows.length; $(id).innerHTML = rows.length ? `<div class="past">${rows.join('')}</div>` : ''; };
  past('history', tasks.map(t => `<button type="button" data-act="open" data-v="${t.id}" aria-current="${t.id === task?.id}"><b>${esc(t.title)}</b><span>${ago(t.at)}</span></button>`));
  past('contacted', contacted.map(maker).filter(Boolean).map(m => `<button type="button" data-act="profile" data-v="${m.id}"><b>${esc(m.name)}</b></button>`));
}
function seen(id) {
  contacted = [id, ...contacted.filter(x => x !== id)].slice(0, 8);
  store('suppliers.contacted', contacted);
  drawSide();
}
const reached = (how, id) => { if (how === 'whatsapp') went = true; recordContact(how, id, { box: how === 'whatsapp' ? need.made : filter === 'all' ? null : filter, qty: how === 'whatsapp' ? +need.qty || null : null, city: null }); seen(id); };

const askFor = kind => `Show ${kind === 'all' ? 'all ' : ''}${wordFor(kind)} manufacturers ${AREA}`;

/* the home screen opens with what the Instagram videos promise, then the makers by what the box is made of: a few to look at
   without a tap (someone arriving from there may not tap anything), all of them, two boxes to try, and their own file.
   The message box waits at the foot */
const PEEK = 4;
/* a drawing for each kind, so nobody has to know what "mono carton" means: the studio's lid-and-base, mailer and tuck-end */
const KIND_ART = { rigid: [{ r: 'rigid', kind: 'lid', lidDepth: 0.3 }, [2, 1.5, 0.75]], corrugated: [{ r: 'mailer' }, [3, 2.2, 0.9]],
  carton: [{ r: 'carton', seam: true }, [1, 1, 2.6]] };
let peek = 'all';
const TRIES = {
  all: ['1,000 mailer boxes, 12 × 9 × 4 in, full colour', '1,000 matte pouches with zipper', '500 rigid magnetic boxes'],
  rigid: ['500 rigid magnetic boxes', '300 rigid boxes, 30 × 20 × 8 cm, full colour'],
  corrugated: ['1,000 corrugated mailer boxes, full colour', '500 corrugated shipping boxes, 12 × 9 × 4 in'],
  carton: ['2,000 mono cartons, logo only', '1,000 tuck-end mono cartons, full colour, matte'],
};
function rowsFor(kind) {
  peek = kind;
  $('peek').innerHTML = fitting(kind).slice(0, PEEK).map(peekCard).join('');
  document.querySelectorAll('.kinds button').forEach(b => b.setAttribute('aria-pressed', b.dataset.v === kind));
  $('rows').innerHTML = [['filter', kind, `Show all ${named(kind, fitting(kind).length)}`],
    ...TRIES[kind].map(x => ['try', x, x]), ['upload', '', 'Upload a picture or design of your box']]
    .map(([act, v, label]) => follow(act, v, label)).join('');
}

/* ---------- what they need ---------- */
let loading = null;
const studio = () => loading ||= loadCatalog(false).then(([c, d, o]) => (ready = { E: c.enums, designs: d.designs, options: o }))
  .catch(e => { loading = null; throw e; });
/* the materials this maker works in; a maker who lists none of the three can still be asked for any */
function madeBy(m) {
  const has = Object.keys(KINDS).filter(k => ready.options.materials[k] && (KINDS[k].types.some(t => t in m.types)));
  return has.length ? has : Object.keys(KINDS).filter(k => ready.options.materials[k]);
}
/* the studio's designs in that material, this maker's own box types first among them if any match */
function designsFor(m, mat) {
  const all = ready.designs.filter(d => d.family !== 'insert' && ready.options.materials[mat].designs.includes(d.code));
  const theirs = all.filter(d => typesFor({ family: d.family, code: d.code, material: mat, fluted: mat === 'corrugated' }).some(t => t in m.types));
  return theirs.length ? theirs : all;
}
const sizeMm = () => need.size.map(v => Math.round(parseFloat(v) * UNITS[need.unit] * 10) / 10);
const sizeOk = () => sizeMm().every(v => v >= 10 && v <= 1500);
const missing = () => [!need.made && ['made', 'material'], !need.design && ['design', 'box type'],
  !sizeOk() && ['size', need.size.every(Boolean) ? 'size from 1 to 150 cm a side' : 'size'],
  !(+need.qty >= 1) && ['qty', 'how many boxes'], !need.print && ['print', 'print']].filter(Boolean);
const stillNeeded = () => missing().map(([, words]) => words);
/* after a tap with something left out: those questions stay marked until they're answered */
function point() {
  const left = new Set(pointing ? missing().map(([k]) => k) : []);
  $('need').querySelectorAll('[data-q]').forEach(el => el.classList.toggle('left', left.has(el.dataset.q)));
}

const chip = (act, v, on, label) => `<button type="button" data-act="${act}" data-v="${v}" aria-pressed="${!!on}">${label}</button>`;
const q = (label, inner, key = '') => `<div class="ask-q" data-q="${key}"><span>${label}</span>${inner}</div>`;
function addOns() {
  const all = [...ready.options.extras.map(v => ['extras', v, EXTRAS[v]]), ...Object.keys(FEATURES).map(v => ['features', v, FEATURES[v]])];
  const on = all.filter(([k, v]) => need[k].includes(v)).map(a => a[2]);
  return `<details class="drop" data-k="addons"><summary>${esc(on.join(', ') || 'None')}</summary>
    <div class="drop-list">${all.map(([k, v, label]) => `<button type="button" class="tick" data-act="addon" data-v="${k}:${v}" aria-pressed="${need[k].includes(v)}">${label}</button>`).join('')}</div></details>`;
}
function footer(url) {
  const left = stillNeeded();
  return url ? `<a class="btn" href="${esc(url)}" target="_blank" rel="noopener" data-act="openedWhatsApp">${WA_ICON}Open WhatsApp</a>`
    : `${left.length ? `<p class="small muted" id="left">Still needed: ${left.join(', ')}.</p>` : ''}<button type="button" class="btn" data-act="send" ${sending ? 'disabled' : ''}>${WA_ICON}${sending ? 'Adding your details…' : 'Open WhatsApp'}</button>`;
}
function sheet() {
  const box = $('need'), { m } = listed.get(who);
  const head = `<div class="ask-h"><div><span class="small muted">WhatsApp</span><b>${esc(m.name)}</b></div><button type="button" class="x" data-act="closeAsk" aria-label="Close">✕</button></div>`;
  if (!ready) { box.innerHTML = `${head}<div class="ask-body"><p class="muted">Loading…</p></div>`; return; }
  const mats = madeBy(m);
  if (!mats.includes(need.made)) need.made = mats.includes(filter) ? filter : mats.length === 1 ? mats[0] : need.design && mats.find(k => materialsOf(need.design).includes(k)) || null;
  let designs = need.made ? designsFor(m, need.made) : [];
  if (need.design && need.made && !materialsOf(need.design).includes(need.made)) need.design = null;
  // the one they asked for stays, even if this maker doesn't list that kind: they can say no
  const wanted = need.made && ready.designs.find(d => d.code === need.design);
  if (wanted && !designs.includes(wanted)) designs = [wanted, ...designs];
  const shown = allDesigns ? designs : designs.slice(0, 6);
  const picked = designs.find(d => d.code === need.design);
  if (picked && !shown.includes(picked)) shown.splice(shown.length - 1, 1, picked);
  const top = box.querySelector('.ask-body')?.scrollTop || 0;
  box.innerHTML = `${head}<div class="ask-body">
    ${q('Made of', `<div class="seg">${mats.map(k => chip('made', k, need.made === k, KINDS[k].label)).join('')}</div>`, 'made')}
    ${need.made ? q('Box type', `<div class="alts">${shown.map(d => `<button type="button" data-act="design" data-v="${d.code}" aria-pressed="${need.design === d.code}"><span class="thumb" data-thumb="${d.code}"></span><b>${esc(d.name)}</b></button>`).join('')}</div>
      ${designs.length > 6 ? `<button type="button" class="link" data-act="allDesigns" data-v="">${allDesigns ? 'Show fewer' : `Show all ${designs.length}`}</button>` : ''}`, 'design') : ''}
    ${q('Inside size', `<div class="dims">${['Length', 'Width', 'Height'].map((n, i) => `<input type="number" inputmode="decimal" min="0" step="any" data-size="${i}" placeholder="${n}" aria-label="${n}" value="${esc(need.size[i])}">`).join('')}</div>
      <div class="seg units">${Object.keys(UNITS).map(u => chip('unit', u, need.unit === u, u)).join('')}</div>`, 'size')}
    ${q('How many boxes', `<input type="number" inputmode="numeric" min="1" step="1" data-qty aria-label="How many boxes" value="${esc(need.qty)}">`, 'qty')}
    ${q('Print', `<div class="seg">${Object.entries(PRINTS).map(([k, label]) => chip('print', k, need.print === k, label)).join('')}</div>`, 'print')}
    ${need.made === 'corrugated' ? q('Board ply', `<select data-ply aria-label="Board ply">${[['', 'Not sure'], ['3', '3-ply'], ['5', '5-ply'], ['7', '7-ply']].map(([v, label]) => `<option value="${v}" ${need.ply === v ? 'selected' : ''}>${label}</option>`).join('')}</select>`) : ''}
    <details class="more" ${moreOpen ? 'open' : ''}><summary>Add a file, finish or note</summary><div>
      ${q('Design or picture', `<input type="file" data-files multiple accept="application/pdf,image/png,image/jpeg,image/webp,video/*">${files.length ? `<p class="small muted">${files.map(f => esc(f.name)).join(', ')}</p>` : ''}`)}
      ${q('Used for', `<div class="seg">${Object.entries(USED).map(([k, label]) => chip('usage', k, need.usage === k, label)).join('')}</div>`)}
      ${q('Finish', `<select data-finish aria-label="Finish">${ready.options.finishes.map(v => `<option value="${v}" ${need.finish === v ? 'selected' : ''}>${esc(v === 'none' ? 'No finish' : ready.E.finish[v])}</option>`).join('')}</select>`)}
      ${q('Add-ons', addOns())}
      ${q('Anything else', `<textarea rows="2" maxlength="300" data-note aria-label="Anything else">${esc(need.note)}</textarea>`)}
    </div></details>
  </div><div class="ask-f">${footer()}</div>`;
  box.querySelectorAll('[data-thumb]').forEach(el => el.append(thumb(el.dataset.thumb)));
  box.querySelector('.ask-body').scrollTop = top;
  point();
}
const thumbs = new Map();
function thumb(code) {
  if (!thumbs.has(code)) { const d = ready.designs.find(x => x.code === code); thumbs.set(code, drawBox(d.art_recipe, d.art_dims, { colour: 'kraft', sw: 1.3 })); }
  return thumbs.get(code).cloneNode(true);
}
/* redraw keeps the add-ons list open while several are ticked */
function redraw() {
  const open = !!$('need').querySelector('details.drop[open]');
  keep(); sheet();
  if (open) { const d = $('need').querySelector('details.drop'); if (d) d.open = true; }
}
/* typed fields only update the button and what's still needed, so the field being typed in stays */
const typed = () => { keep(); point(); $('need').querySelector('.ask-f').innerHTML = footer(); };

function ask(id) {
  who = id; allDesigns = false; moreOpen = !!files.length; sending = false; pointing = false; went = false;
  const from = turns.length ? filter : peek;                  // the list they came from
  if (from in KINDS && need.made !== from) { need.made = from; need.design = null; }
  if ($('profile').open) $('profile').close();
  sheet(); $('need').showModal();
  studio().then(() => who === id && sheet()).catch(() => {
    const body = $('need').querySelector('.ask-body');
    if (body) body.innerHTML = '<p>Couldn’t load the box options. Close this and try again.</p>';
  });
}

/* for the admin page: what was still unanswered when WhatsApp didn't open. The question's name only, never an answer */
const unanswered = () => missing().map(([k]) => k).join(' ');
function leftPanel() {
  if (went || sending) return;                               // they reached WhatsApp, or are on their way
  went = true;                                               // once for each time the panel is opened
  track('find_click', { act: 'left', v: unanswered() });
}

/* ---------- the message ---------- */
function rows() {
  const d = ready.designs.find(x => x.code === need.design);
  const finish = [need.finish !== 'none' && ready.E.finish[need.finish], ...need.extras.map(x => EXTRAS[x]), ...need.features.map(x => FEATURES[x])].filter(Boolean);
  return [['Box', d.name], ['Quantity', fmt(+need.qty)], need.usage && ['Used for', USED[need.usage]],
    ['Inside size', `${need.size.join(' × ')} ${need.unit}`], ['Material', KINDS[need.made].label],
    need.made === 'corrugated' && need.ply && ['Board', `${need.ply}-ply`], ['Printing', PRINTS[need.print]], need.made === 'rigid' && need.wrap && ['Wrap', WRAP_LABEL[need.wrap]],
    finish.length && ['Finish', finish.join(', ')], need.note.trim() && ['Note', need.note.trim().replace(/\s+/g, ' ')]].filter(Boolean);
}
function send() {
  if (sending) return;
  if (stillNeeded().length) {
    track('find_click', { act: 'blocked', v: unanswered() });
    pointing = true; point();
    $('need').querySelector('.ask-q.left')?.scrollIntoView({ block: 'center', behavior: 'smooth' });
    return toast(`Still needed: ${stillNeeded().join(', ')}`);
  }
  const m = maker(who), said = rows(), mine = [...files];
  const spec = { design: need.design, material: need.made, inner_dims: sizeMm(), ...(need.made === 'corrugated' && need.ply && { ply: +need.ply }) };
  const key = JSON.stringify([said, mine.map(f => [f.name, f.size])]);
  const write = link => `https://wa.me/91${m.whatsapp}?text=${encodeURIComponent([`Hi ${m.name} team, I found you on ${HERE}`, 'I’d like a quote for custom boxes:',
    ...said.map(([k, v]) => `• ${k}: ${v}`), 'Please share your rate per box, any die charge, your minimum order and lead time.'].join('\n')
    + (link ? `\n\nAll my details${mine.length && !link.missed ? ', files' : ''} and dieline: ${link.url}` : ''))}`;
  const done = () => reached('whatsapp', m.id);
  const made = shared(key);
  if (made) { window.open(write(made), '_blank', 'noopener'); done(); return; }
  // without files the link takes a moment: a tab opened now can't be blocked. With files, a button follows
  const tab = mine.length ? null : window.open('', '_blank');
  if (tab) { tab.opener = null; tab.document.title = 'WhatsApp'; tab.document.body.textContent = 'Adding your box details…'; }
  const at = who;
  sending = true; typed();
  share(key, { rows: said, words: [], spec }, mine).catch(() => null).then(link => {
    sending = false;
    const url = write(link);
    if (link?.missed) toast('Some files didn’t fit the link. Send them in the chat');
    if (!link) toast('Couldn’t add the link. Your details are in the message');
    if (tab) { tab.location.replace(url); done(); }
    if (who !== at || !$('need').open) return;
    $('need').querySelector('.ask-f').innerHTML = tab ? footer() : footer(url);
  });
}
const warning = $('toast');                       // held here: redrawing the sheet takes it out of the page
function toast(msg) {
  // inside the open sheet, or it would sit behind it
  ($('need').open ? $('need') : document.body).append(warning);
  warning.textContent = msg; warning.classList.add('show');
  clearTimeout(toast.timer); toast.timer = setTimeout(() => warning.classList.remove('show'), 2600);
}

/* ---------- taps and typing ---------- */
const ACT = {
  filter: v => {                                            // asking for a kind of maker is a message like any other
    leaveMenu();
    if (reading) return;
    filter = v;
    if (v in KINDS && need.made !== v) { need.made = v; need.design = null; }
    push({ you: askFor(v), said: [], failed: '', quick: true });
  },
  rail: () => $('app').classList.toggle(matchMedia('(max-width: 899px)').matches ? 'open' : 'slim'),
  newTask,
  open: openTask,
  try: v => hear(v),
  tab: v => rowsFor(peek === v ? 'all' : v),            // a second tap on the same box shows every maker again
  upload: () => $('upload').click(),
  more: () => { shown += 12; drawList(); },
  profile: v => showProfile(+v),
  closeProfile: () => $('profile').close(),
  copyLink: v => copyLink(maker(+v)),
  compare: v => toggleCompare(v),
  city: v => { cityFilter = v; shown = 9; drawList(); },
  query: v => { const all = searchTexts(), cur = picked(), next = cur.includes(v) ? cur.filter(x => x !== v) : [...cur, v];
    if (!next.length) return;                                    // at least one query stays on
    pickedQ = next.length === all.length ? null : next; shown = 9; drawList(); },
  openCompare: () => showCompare(),
  closeCompare: () => $('compare').close(),
  clearCompare: () => { compare = []; kept('suppliers.compare', compare); drawCompare(); drawList(); $('compare').close(); },
  ask: v => ask(+v),
  closeAsk: () => $('need').close(),
  made: v => { need.made = v; need.design = null; allDesigns = false; redraw(); },
  design: v => { need.design = v; redraw(); },
  allDesigns: () => { allDesigns = !allDesigns; redraw(); },
  unit: v => { need.unit = v; redraw(); },
  print: v => { need.print = v; redraw(); },
  usage: v => { need.usage = need.usage === v ? null : v; redraw(); },
  addon: v => { const [k, x] = v.split(':'); need[k] = need[k].includes(x) ? need[k].filter(y => y !== x) : [...need[k], x]; redraw(); },
  send,
  openedWhatsApp: () => reached('whatsapp', who),
};
const leaveMenu = () => $('app').classList.remove('open');
const COUNTED = new Set(['filter', 'profile', 'ask', 'tab']);                // what the admin page counts as a tap
document.addEventListener('click', e => {
  const c = e.target.closest('[data-contact]');
  if (c) reached(c.dataset.contact, +c.dataset.maker);
  // a photo on a card opens that maker here, not the photo's own site; the profile links to it
  const photo = e.target.closest('.shots a') && !e.target.closest('#profile');
  if (photo) e.preventDefault();
  const t = photo ? e.target.closest('li')?.querySelector('[data-act=profile]') : e.target.closest('[data-act]');
  if (!t || t.disabled) return;
  if (COUNTED.has(t.dataset.act)) track('find_click', { act: t.dataset.act, v: t.dataset.v || '' });
  ACT[t.dataset.act]?.(t.dataset.v, t);
});
document.addEventListener('click', e => {
  if (!e.target.closest('details.drop')) document.querySelectorAll('details.drop[open]').forEach(d => { d.open = false; });
});
document.addEventListener('input', e => {
  const t = e.target;
  if (t.id === 'search') { find = t.value; return drawList(); }
  if (t.dataset.size !== undefined) { need.size[+t.dataset.size] = t.value; return typed(); }
  if (t.dataset.qty !== undefined) { need.qty = t.value; return typed(); }
  if (t.dataset.note !== undefined) { need.note = t.value; keep(); }
});
document.addEventListener('change', e => {
  const t = e.target;
  if (t.dataset.ply !== undefined) { need.ply = t.value; keep(); }
  if (t.dataset.finish !== undefined) { need.finish = t.value; keep(); }
  if (t.id === 'upload') { const picked = [...t.files]; t.value = ''; if (picked.length) hear('', picked); }
  if (t.dataset.files !== undefined) {
    files = [...t.files].slice(0, MAX_FILES);
    if (t.files.length > MAX_FILES) toast(`Up to ${MAX_FILES} files`);
    moreOpen = true; redraw();
  }
});
$('composer').addEventListener('submit', e => {
  e.preventDefault();
  if (reading) return;
  const text = $('say').value;
  $('say').value = '';
  hear(text);
});
$('say').addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('composer').requestSubmit(); } });
$('need').addEventListener('toggle', e => { if (e.target.classList?.contains('more')) moreOpen = e.target.open; }, true);
$('need').addEventListener('close', () => { leftPanel(); if (turns.length && !reading) draw(); });
addEventListener('pagehide', () => { if ($('need').open) { leftPanel(); sendNow(); } });     // or the page is closed on it
for (const id of ['need', 'profile']) $(id).addEventListener('click', e => { if (e.target === e.currentTarget) e.currentTarget.close(); });
$('profile').addEventListener('close', () => setMakerParam(null));
document.addEventListener('error', e => { if (e.target.closest?.('.shots')) e.target.parentElement.remove(); }, true);

try {
  trackVisit();                                              // before the list: leaving while it loads is a visit too
  await loadMakers('/suppliers/makers-all.json');
  for (const el of document.querySelectorAll('[data-count]')) el.textContent = fitting(el.dataset.count).length;
  rowsFor('all');
  for (const el of document.querySelectorAll('[data-kind]')) el.append(drawBox(...KIND_ART[el.dataset.kind], { colour: 'kraft', sw: 1.3 }));
  const last = kept('suppliers.task');
  const same = asked in KINDS && tasks.find(t => t.title === askFor(asked));
  if (same) openTask(same.id);                               // a reload of such a link doesn't start another task
  else if (asked in KINDS) ACT.filter(asked);                // a link that names the kind opens on those makers
  else if (tasks.some(t => t.id === last)) openTask(last);
  else draw();
  const linked = new URLSearchParams(location.search).get('maker');       // a maker's profile link opens its profile
  const linkedMaker = linked && every().find(m => slugOf(m) === linked);
  if (linkedMaker) showProfile(linkedMaker.id);
} catch {
  Object.assign($('failed'), { hidden: false, textContent: 'Couldn’t load the list. Reload the page.' });
}
