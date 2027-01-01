/* The directory's home (manlink.in/): an assistant's workspace. A brand asks for makers, types or attaches their box, or
   picks from the home screen; the reply carries the makers, and what was read narrows them. What's still needed is
   asked when they tap WhatsApp, and the message opens written out, with a link to their details, files and dieline.
   Each search is a task, kept on this device only. */
import { esc } from '/shared/util.js';
import { drawBox } from '/shared/boxart.js';
import { $, fmt, loadCatalog, readFiles, readText, rankBrief, understandText, PRINTS, USED, UNITS, EXTRAS, FEATURES } from '/find/model.js';
import { getFiles, setFiles, fitProblem } from '/project/project-files.js';
import { fieldHtml, answered, valueText, fieldsFor, requiredDone, typesOfKind } from '/project/fields.js';
import { categories, categoryOf } from '/shared/categories.js';
import { typesFor, loadMakers, findMakers, maker, recordContact, every } from '/find/directory.js';
import { share, shared } from '/find/share.js';
import { prepare, fileFields, lookIn } from '/find/read.js';
import { track, trackVisit, sendNow } from '/find/track.js';
import { WA_ICON, contactTag, portfolioLink, nameLink, days, shotsOf, facts, whoHead, typesOf, cardBody, profileRows, MAKES, initials, offers, SHOWN } from '/find/card.js';
import { makerCard, pic, large, cleanAbout } from '/shared/maker-card.js';

const HERE = location.host.replace(/^www\./, '');   // the address this page is on: a message says where the buyer found the maker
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
/* what a brand says the box is wrapped in */
const WRAP_LABEL = { textured: 'Textured wrap', kraft: 'Kraft wrap', velvet: 'Velvet wrap', leather: 'Leather wrap', 'coloured paper': 'Coloured paper wrap', 'printed art': 'Printed art wrap' };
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
let pendingFiles = [];                                 // picked with the box; they go out with the next message, not on their own
let files = [], who = null, allDesigns = false, moreOpen = false, sending = false, ready = null, pointing = false, went = true;
let chosenProj = null, chosenFiles = [];                 // the saved project the message sends; typing a new quote clears it
const listed = new Map(), told = new Set();
const store = (k, v) => {
  try { if (v === undefined) return JSON.parse(localStorage.getItem(k)); localStorage.setItem(k, JSON.stringify(v)); } catch { /* blocked */ }
  return null;
};
const RECENT = 5;                                             // recent searches kept on this device
let tasks = (store('suppliers.tasks') || []).slice(0, RECENT), task = null, turns = [];
let projects = store('suppliers.projects') || [];                // projects: what someone is buying (project.html)
const MAX_SHOWN = 50;                                           // the most makers on one search
let reading = false, visit = 0, shown = MAX_SHOWN;
let contacted = store('suppliers.contacted') || [];

/* ---------- the makers in a reply ---------- */
const contact = (m, sm = 'sm', label = 'WhatsApp') => m.whatsapp ? `<button type="button" class="btn ${sm} wa" data-act="ask" data-v="${m.id}">${WA_ICON}${label}</button>`
  : m.phone ? `<a class="btn ${sm} ghost" ${contactTag(m, 'call')} href="tel:${esc(m.phone.replace(/[^\d+]/g, ''))}">Call</a>` : '';
const kindTypes = () => filter === 'all' ? [] : KINDS[filter].types;
/* a result: a photo when they have one, then name, place, rating, what they make, minimum order, why shown, and the actions */
function card({ m, moq, fit, kind = filter, via }) {
  listed.set(m.id, { m, moq });
  // the card says what matches the brief; what a maker does not state is read on the profile
  const why = via?.length ? `Found for: ${via.join(' and ')}` : fit?.hits.length ? `${need.pouch ? 'Matches your pouch' : 'Matches your box'}: ${fit.hits.join(', ')}` : '';
  return makerCard({ m, moq, kind, types: typesOf(m, { types: kind === 'all' ? [] : KINDS[kind].types }), why, contact: contact(m, 'sm'), link: linkOf(m) });
}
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
let working = 0;                                                // searches still ranking: the list waits for them, it never shows 0 meanwhile
let semantic = null;                                            // { key: the brief it was scored for, scores: {id: similarity} }
let semanticQ = null;                                           // closest makers: { key, byQuery: {query: {id: similarity}} }, one retrieval per query
let pickedQ = null;                                             // the queries the brand has chosen to see; null means every query
/* the last message, when it has words the page cannot place (“cosmetics”) and no box type */
/* a message with no box type that the rules cannot place: an unknown word, or a generic box for something unnamed (“box for oil”);
   bottles, jars, labels and the like keep their own reply */
const lastTyped = () => { const t = turns.filter(t => !t.busy).at(-1); if (!t || t.quick) return null; return t; };   // every typed message, and every file, is ranked by the AI
const wordsOnly = () => !!lastTyped();
const lastFailed = () => !!turns.filter(t => !t.busy).at(-1)?.failed;   // the AI could not read the last message: no makers are shown for it                           // so every typed brief uses the AI query ranking
/* the makers closest to those words, best first: those within CLOSE of the best score (scores bunch together, so the
   margin, not a fixed count or score, decides how many), at most MAX_SHOWN */
const CLOSE = 0.10;                                              // how far below the best score a maker can be and still count as relevant
/* the queries on show: the brand's own choice, or by default only the AI's most likely one (the first it wrote); the rest are a tap away */
const picked = () => { const all = searchTexts(); const kept = pickedQ ? all.filter(q => pickedQ.includes(q)) : []; return kept.length ? kept : all.slice(0, 1); };
/* the closest makers for the picked queries: each query keeps the makers within CLOSE of its own best score (at most MAX_SHOWN),
   a maker found by several queries appears once, with every query that found it */
function closestRows(anyCity, qs = picked()) {
  if (!wordsOnly() || !semanticQ || semanticQ.key !== briefText()) return [];
  const pool = every(), rows = new Map();                  // the cut-off is set over every city, so a city's list and its button count agree
  for (const q of qs) {
    const sc = semanticQ.byQuery[q] || {};
    const cand = pool.filter(m => sc[m.id] !== undefined).sort((a, b) => sc[b.id] - sc[a.id]);
    if (!cand.length) continue;
    const best = sc[cand[0].id];
    for (const m of cand.filter(m => sc[m.id] >= best - CLOSE).slice(0, MAX_SHOWN)) {
      const row = rows.get(m.id) || { m, moq: m.moq || null, fit: fitOf(m, 'all'), via: [], score: -Infinity };
      row.via.push(q); row.score = Math.max(row.score, sc[m.id]); row.rank = Math.min(row.rank ?? Infinity, searchTexts().indexOf(q)); rows.set(m.id, row);
    }
  }
  return [...rows.values()].filter(r => anyCity || !cityFilter || r.m.city === cityFilter)
    .sort((a, b) => a.rank - b.rank || b.score - a.score);       // the likeliest query's makers first
}
/* debugging: the exact text sent to the retrieval layer for the closest makers */
/* the short queries searched for the closest makers: one per kind that fits or is possible, each searched on its own */
const searchTexts = () => { const t = lastTyped(); return t.understood?.queries?.length ? t.understood.queries : [t.media && t.what ? t.what : t.you]; };
/* which kind a short query is for, from how the server writes it */
const kindOfQuery = q => /pouch/i.test(q) ? 'pouch' : /rigid/i.test(q) ? 'rigid' : /corrugated/i.test(q) ? 'corrugated' : /carton/i.test(q) ? 'carton' : null;
// what each kind of box is for, in the words a buyer reads (the box type, not any maker's claim)
const KIND_LABEL = { corrugated: ['Corrugated carton', 'For large or heavy items'], carton: ['Printed folding carton', 'For lightweight items with full-colour print'], rigid: ['Rigid box', 'For gifts and premium packs'], pouch: ['Pouch', 'For light, flexible packs'] };
const drawQueries = () => {
  const el = $('queries');
  if (!el) return;
  const qs = wordsOnly() && semanticQ && semanticQ.key === briefText() ? searchTexts() : [];
  el.innerHTML = qs.length > 1 ? qs.map(q => {
    const rows = closestRows(true, [q]), kind = kindOfQuery(q), label = KIND_LABEL[kind] || [q, ''];
    const n = rows.length >= MAX_SHOWN ? `${MAX_SHOWN}+` : rows.length;
    return `<button type="button" data-act="query" data-v="${esc(q)}" title="${esc(label[1] ? `${label[0]}: ${label[1]}` : q)}" aria-pressed="${picked().includes(q)}"><span class="qt">${esc(label[0])}</span><span class="qn">${n}</span></button>`;
  }).join('') : '';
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
/* the words the AI reads for a message: the earlier messages of this search come first, so a follow-up such as “in Mumbai”
   keeps the brief it follows (“packaging for shoes”). A new search still starts from its own message: the AI sees what was said. */
function readingWords(t) {
  const earlier = turns.slice(0, turns.indexOf(t)).filter(x => !x.busy && !x.quick && !x.failed && !x.media && x.you).map(x => x.you);
  return [...earlier.slice(-4), t.media ? (t.what || t.you) : t.you].join('. ');   // a file goes in as what the AI read in it, not its file name
}
function readLine(t) {
  return (t.what && !/^(the )?(box|boxes|it|this)$/i.test(t.what) ? `<p class="read">Read as “${esc(t.what)}”.</p>` : '') + (t.typo ? `<p class="read">${esc(t.typo)}</p>` : '');
}
/* an earlier search keeps its result in the thread, collapsed; opening it shows what was read and what it said */
function earlier(t) {
  const count = t.found != null ? ` · ${fmt(t.found)} makers` : '';
  const sum = t.understood?.summary ? `<p>${esc(t.understood.summary)}</p>` : '';
  return `<details class="earlier"><summary>Earlier result${count}</summary>${readLine(t)}${chips(t.said)}${sum}</details>`;
}
/* no box type, but words: the AI says what they mean, then every maker is scored against that */
async function rankClosest() {
  const t = lastTyped();
  if (!t) return;
  if (!t.understood) {
    seeking = t.you; draw();
    const u = await understandText({ text: readingWords(t) }).catch(() => null);
    if (lastTyped() !== t) return;                               // they moved on meanwhile
    t.understood = u?.understanding || {};                       // {} when the AI is off: the reply keeps their words
    seeking = ''; draw();
  }
  if (t.understood?.box_types?.length && t.understood.box_types.every(b => b.fit === 'not a typical fit')) { draw(); return; }   // none of our box kinds fit: no makers to show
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
/* the list is only drawn once the ranking is back: until then the brief shows as working, never as zero makers */
async function rankByBrief() {
  try { await rankByBriefNow(); }
  finally { working = Math.max(0, working - 1); draw(); }
}
async function rankByBriefNow() {
  if (wordsOnly()) return rankClosest();
  if (nameless()) return undefined;
  const key = briefText(), ids = matching(filter).slice(0, 400).map(x => x.m.id);
  if (!key || !ids.length) return;
  const r = await rankBrief({ text: key, ids }).catch(() => null);
  if (!r?.scores || key !== briefText()) return;                // off, failed, or the brief changed meanwhile: keep the rules order
  semantic = { key, scores: r.scores };
  drawList();
}
function matching(kind, anyCity = false, uncapped = false) {
  if (nameless() || wordsOnly()) return closestRows(anyCity);
  const qty = +need.qty, scores = semantic && semantic.key === briefText() ? semantic.scores : null;
  const rows = (need.pouch ? pouchRows() : fitting(kind)).filter(({ m }) => anyCity || !cityFilter || m.city === cityFilter).filter(({ moq }) => !(moq?.stated && qty >= 1 && moq.v > qty))
    .map(row => ({ ...row, fit: fitOf(row.m, kind) })).sort((a, b) => {
      const x = scores?.[a.m.id], y = scores?.[b.m.id];
      if (x !== undefined || y !== undefined) return x === undefined ? 1 : y === undefined ? -1 : y - x;
      return b.fit.pts - a.fit.pts;
    });
  // relevance decides how many: with the server's scores, makers well below the best of these stop the list; never more than MAX_SHOWN
  const known = scores ? rows.map(r => scores[r.m.id]).filter(x => x !== undefined) : [];
  const best = known.length ? Math.max(...known) : null;
  return rows.filter(r => best === null || scores[r.m.id] === undefined || scores[r.m.id] >= best - CLOSE).slice(0, uncapped ? undefined : MAX_SHOWN);
}
function drawCities(kind) {
  const el = $('cities');
  if (!el) return;
  const all = matching(kind, true, true);                  // the counts are the whole list, not the 50 shown
  el.innerHTML = `<label class="citybox"><span>City</span><select id="citypick">${[['', 'All cities', all.length], ...CITIES.map(c => [c, c, all.filter(({ m }) => m.city === c).length])]
    .map(([v, label, n]) => `<option value="${esc(v)}"${cityFilter === v ? ' selected' : ''}>${esc(label)} (${n})</option>`).join('')}</select></label>`;
}
function drawList() {
  if (!$('list')) return;
  if (reading || working > 0) {                                // still working: say so, with placeholders where the makers will be
    $('queries').innerHTML = ''; $('cities').innerHTML = ''; $('more').innerHTML = ''; $('list').innerHTML = '';   // the one waiting line is in the reply above
    return;
  }
  if (filter !== 'all' && !KINDS[filter]) filter = 'all';      // a saved task with a kind we no longer list shows every maker
  const words = find.trim().toLowerCase();
  drawQueries();
  drawCities(filter);
  const fits = matching(filter).filter(({ m }) => !words || `${m.name} ${m.area} ${m.city || ''}`.toLowerCase().includes(words));
  // with a quantity, say how many of all the makers for this box can take it (the menu counts all of them)
  const total = !nameless() && !wordsOnly() && filter !== 'all' && !need.pouch && +need.qty >= 1 && !words && !cityFilter ? fitting(filter).length : 0;
  const countEl = $('count');                                   // the reply's count line is not in every reply (a reading has none)
  if (countEl) countEl.textContent = fits.length ? ((nameless() || wordsOnly()) ? `${fits.length} closest makers`
    : total > fits.length ? `${fits.length} of ${total} ${wordFor(filter)} makers can take ${fmt(+need.qty)} pieces ${areaNow()}` : named(filter, fits.length))
    : lastFailed() ? 'Makers show once your message can be read.' : nameless() ? 'Describe your box to see makers.' : 'No manufacturer by that name or area.';
  // one listing that cannot be drawn leaves itself out; the others still show
  $('list').innerHTML = fits.slice(0, shown).map(x => { try { return card(x); } catch (e) { console.error('maker card', e); return ''; } }).join('');
  $('more').innerHTML = fits.length > shown ? `<button type="button" class="pill" data-act="more">View more manufacturers ›</button>` : '';
  if (fits.length && !words && !told.has(filter)) {                 // for the admin page: listed once a visit
    told.add(filter);
    track('find_shown', { ids: fits.map(f => f.m.id), quoting: [], box_no: filter, box: filter === 'all' ? '' : KINDS[filter].label });
  }
}

/* the profile: a header with the decision facts, then only the sections the listing actually supports.
   Nothing is shown under a heading unless the data has something to say there. */
const chipsOf = xs => xs.length ? `<div class="chips">${xs.map(x => `<span>${esc(x)}</span>`).join('')}</div>` : '';
const sectionOf = (title, inner) => inner ? `<section class="psec" id="s-${title.toLowerCase().replace(/[^a-z]+/g, '-')}"><h3>${esc(title)}</h3>${inner}</section>` : '';
const factsOf = pairs => { const ok = pairs.filter(([, v]) => v); return ok.length ? `<dl class="facts">${ok.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>` : ''; };

function heroOf(m) {
  const place = [m.city, m.area].filter(Boolean).join(' · ');
  const types = Object.keys(m.types || {}).map(MAKES);
  const r1 = Number(m.rating);
  const rating = m.rating ? `<span class="pstar"><b class="star">★</b> ${Number.isFinite(r1) ? r1.toFixed(1) : esc(m.rating)}${m.reviews ? ` <i>· ${fmt(m.reviews)} reviews</i>` : ''}</span>` : '';
  const since = m.since ? `<span>Since ${esc(m.since)}</span>` : '';
  const head = `<header class="phead">
    <span class="plogo" aria-hidden="true">${esc(initials(m.name))}</span>
    <div class="phead-main">
      <h2 class="pname">${nameLink(m)}</h2>
      <p class="pmeta">${[place && `<span>${esc(place)}</span>`, since].filter(Boolean).join(' <b aria-hidden="true">·</b> ')}</p>
      ${rating ? `<p class="pmeta">${rating}</p>` : ''}
      ${chipsOf(types)}
    </div>
  </header>`;
  const cta = `<div class="pcta">${contact(m, 'sm', 'Ask for a quote on WhatsApp')}${m.website ? `<a class="btn sm ghost" ${contactTag(m, 'website')} href="${esc(m.website)}">Website ↗</a>` : ''}${portfolioLink(m)}<button type="button" class="btn sm ghost" data-act="copyLink" data-v="${m.id}">Copy link</button></div>`;
  return { head, cta };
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
    if (isFactoryPhoto(p)) continue;                   // the factory photos go at the top, never under a product
    const shows = String(p.shows || '').toLowerCase();
    const to = products.find(x => stemsOf(x).some(st => shows.includes(st)));
    if (to) groups.get(to).push(p); else rest.push(p);
  }
  return { groups: [...groups].filter(([, ps]) => ps.length), rest };
}
// a photo of the factory or its premises (the shop floor, machines, the building), by what the photo says it shows
const FACTORY_SHOWN = /\b(factory|plant|shop floor|print floor|floor|premises|building|warehouse|godown|their store|machine|machinery|corrugator|corrugation line|slotter line|laminating|production line|workshop|signboard)\b/i;
const isFactoryPhoto = p => FACTORY_SHOWN.test(p.shows || '');
// the Products photos: each photo under the product it names, then the rest; one grid, the same tile size as the factory photos
function productsOf(m) {
  const d = m.details || {}, names = (d.products || []).filter(Boolean), { groups, rest } = productPhotos(m);
  const shots = [...groups.flatMap(([, ps]) => ps), ...rest];
  if (!names.length && !shots.length) return '';
  return `${names.length ? chipsOf(names) : ''}${shots.length ? `<div class="pgrid">${shots.map(tileOf).join('')}</div>` : ''}`;
}
function profileBody(m, moq) {
  const d = m.details || {};
  const q = moq || m.moq;
  const side = factsOf([['Minimum order', q?.v != null ? `${fmt(q.v)} ${q.v === 1 ? 'piece' : 'pieces'}${q.stated ? '' : ' (estimated)'}` : ''], ['Turnaround', d.turnaround], ['Team', d.staff],
    ['Delivery', m.delivery], ['Samples', m.samples], ['Design help', m.design]]);
  const list = xs => (xs || []).filter(Boolean);
  // ply and flute: one union of what the research read and what the capability list names, shown once in Specifications
  const isPlyOrFlute = x => /^(ply count|flute type)\b/i.test(x);
  const valueOf = x => x.slice(x.indexOf(':') + 1);
  const capItems = Object.values(d.making || {}).flatMap(aspects => Object.values(aspects).flat());
  const plies = [...new Set([...String(d.ply || '').match(/\d+/g) || [], ...capItems.filter(x => /^ply count/i.test(x)).flatMap(x => valueOf(x).match(/\d+/g) || [])])].sort((x, y) => x - y);
  const flutes = [...new Set([...String(d.flute || '').match(/\b[A-F]\b/g) || [], ...capItems.filter(x => /^flute type/i.test(x)).flatMap(x => valueOf(x).match(/\b[A-F]\b/g) || [])])].sort();
  const dropPlyFlute = (aspect, xs) => (plies.length || flutes.length) ? xs.filter(x => !isPlyOrFlute(x)) : xs;
  // one panel per family; each item sits under the label it names (Box style, Material, Printing...)
  const fams = Object.entries(d.making || {}).map(([fam, aspects]) => {
    const pairs = new Map();
    for (const [a, xs] of Object.entries(aspects)) for (const x of dropPlyFlute(a, xs || [])) {
      const i = x.indexOf(':');
      const [k, v] = i > 0 && i < 40 ? [x.slice(0, i).trim(), x.slice(i + 1).trim()] : [a, x];
      pairs.set(k, [...(pairs.get(k) || []), v]);
    }
    return [fam, [...pairs]];
  }).filter(([, ps]) => ps.length);
  const capSel = fams.length > 1 ? `<div class="capsel">${fams.map(([fam], i) => `<button type="button" data-act="capfam" data-v="${i}" aria-pressed="${i === 0}">${esc(fam)}</button>`).join('')}</div>` : '';
  const caps = fams.map(([, ps], i) => `<div class="capfam" id="cap-${i}"${i ? ' hidden' : ''}><dl class="caps">${ps.map(([k, vs]) => `<div><dt>${esc(k)}</dt><dd>${vs.map(v => `<span>${esc(v)}</span>`).join('')}</dd></div>`).join('')}</dl></div>`).join('');
  const about = cleanAbout(d.about);
  const eq = [['Machines', list(m.machines || d.machines)], ['Finishes', list(d.finishes)], ['Certification', list(m.certs || d.certs)], ['Service', list(d.services)]]
    .filter(([, xs]) => xs.length).map(([k, xs]) => `<div class="row"><dt>${k}</dt><dd>${chipsOf(xs)}</dd></div>`).join('');
  const none = t => !t || /^none\b/i.test(String(t).trim());
  // reviews: the score, what buyers praise as a checklist, then what they complained about or to watch for
  const r = Number(m.rating), n = Math.min(5, Math.max(0, Math.round(r)));
  const score = m.rating ? `<div class="rscore"><b>${Number.isFinite(r) ? r.toFixed(1) : esc(m.rating)}</b>${Number.isFinite(r) ? `<span class="stars" aria-label="${r} out of 5">${'★'.repeat(n)}<i>${'★'.repeat(5 - n)}</i></span>` : ''}${m.reviews ? `<span class="rcount">${fmt(m.reviews)} reviews</span>` : ''}</div>` : '';
  const praise = none(m.praise) ? '' : String(m.praise);
  const year = praise.match(/\((\d{4})\)\s*$/)?.[1];
  const items = praise.replace(/\s*\(\d{4}\)\s*$/, '').split(/,\s*/)
    .flatMap((x, i, a) => i === a.length - 1 ? x.split(/\s+and\s+/) : [x]).map(s => s.trim()).filter(Boolean);
  const praised = items.length ? `<p class="rlabel">Buyers praise${year ? ` (${year})` : ''}</p><ul class="praise">${items.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : '';
  const more = [!none(m.complaints) && `<div class="row"><dt>Complaints</dt><dd>${esc(m.complaints)}</dd></div>`,
    m.warns?.length && `<div class="row"><dt>Watch for</dt><dd>${chipsOf(m.warns)}</dd></div>`].filter(Boolean).join('');
  const reviews = `${score}${praised}${more ? `<div class="rows">${more}</div>` : ''}`;
  const main = [
    sectionOf('About', about ? `<p class="about">${esc(about)}</p>` : ''),
    sectionOf('Capabilities', caps ? `${capSel}${caps}` : ''),
    sectionOf('Products', productsOf(m)),
    sectionOf('Equipment & certificates', eq ? `<div class="rows">${eq}</div>` : ''),
    sectionOf('Specifications', factsOf([['GSM', d.gsm], ['Ply', plies.join(', ')], ['Flute', flutes.join(', ')], ['Colours', d.colours], ['Capacity', d.capacity]])),
    sectionOf('Reviews', reviews),
  ].join('');
  return { main, side };
}

/* every maker has a link to its profile: /?maker=<name and city>; the link opens that profile */
const slugOf = m => `${m.name} ${m.city}`.normalize('NFKD').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const linkOf = m => `${location.origin}/?maker=${slugOf(m)}`;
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
/* the photos: the first one large at full size, the rest as thumbnails that share its row */
// one photo tile: the same 4:3 box everywhere in the profile, the photo cropped to fill it
const tileOf = p => `<figure><a href="${esc(p.url)}" target="_blank" rel="noopener" title="${esc(p.shows)}"><img src="${esc(large(p) || p.small || p.url)}" alt="${esc(p.shows)}" loading="lazy" decoding="async" referrerpolicy="no-referrer"></a></figure>`;
const galleryOf = photos => `<div class="pgrid">${photos.map(tileOf).join('')}</div>`;
/* a photo that does not load drops out; when none is left, the gallery and its tab go */
function dropBrokenPhotos(box) {
  box.querySelectorAll('.pgal img, .pgrid img').forEach(img => img.addEventListener('error', () => {
    img.closest('figure')?.remove();
    if (!box.querySelector('.pgal img')) { box.querySelector('.pgal')?.remove(); box.querySelector('.ptabs [data-v="s-work"]')?.remove(); }
  }));
}

// the full details (products, making, machines, finishes...) come with a profile, not with the list: one file, fetched the first time a profile opens
let detailsAll = null;
async function withDetails(m) {
  if (!m || m.detailsFull) return m;
  detailsAll ??= fetch('/manufacturers/makers-details.json').then(r => r.json());
  m.details = { ...(m.details || {}), ...((await detailsAll)[String(m.id)] || {}) };
  m.detailsFull = true;
  return m;
}
async function showProfile(id) {
  const { m, moq } = listed.get(id) || { m: maker(id), moq: null };
  if (!m) return;
  await withDetails(m);
  const box = $('profile');
  const { main, side } = profileBody(m, moq);
  const { head, cta } = heroOf(m);
  // the top photos are the factory and its premises; every other photo is under Products
  const photos = (m.photos || []).filter(isFactoryPhoto);
  const tabs = [...(photos.length ? [['s-work', 'Work']] : []), ...[...main.matchAll(/id="(s-[a-z-]+)"><h3>([^<]+)<\/h3>/g)].map(([, id, title]) => [id, title])]
    .map(([id, title]) => `<button type="button" data-act="ptab" data-v="${id}">${title}</button>`);
  box.innerHTML = `<div class="makers"><div class="prof">
    <div class="prof-top"><button type="button" class="prof-back" data-act="closeProfile">← Back to results</button><span class="prof-brand">manlink<i></i></span></div>
    <div class="pwrap">
      <aside class="pside">
        ${head}
        ${cta}
        ${side ? `<section class="pcard">${side}</section>` : ''}
        <p class="src">From their website and public listings. Not checked on a visit.</p>
      </aside>
      <div class="pmainwrap">
        ${photos.length ? `<section class="pgal" id="s-work"><h3>Work</h3>${galleryOf(photos)}</section>` : ''}
        ${tabs.length ? `<nav class="ptabs" aria-label="Sections">${tabs.join('')}</nav>` : ''}
        <div class="pmain">${main}</div>
      </div>
    </div></div></div>`;
  dropBrokenPhotos(box);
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
    ...(r.quantity && { quantity: r.quantity }), ...(r.city && { city: r.city }), ...fileFields(r, material, ready.options) };
}
/* what the AI read, as the page takes it: the box in words first, then the fields it set */
const readAs = (read, unit) => take(fromFile(read), unit);
async function hear(text, list) {
  text = text.trim();
  if (reading || (!text && !list)) return;
  if (list && list.length > MAX_FILES) return toast(`Up to ${MAX_FILES} files`);
  const names = list ? list.map(f => f.name).join(', ') : '';
  const turn_ = { you: list ? [text, names].filter(Boolean).join(' · ') : text, busy: true, said: [], failed: '', media: !!list };
  const at = visit;
  reading = true;
  push(turn_);
  track('find_click', list ? { act: 'upload', v: [...new Set(list.map(f => f.type === 'application/pdf' ? 'PDF' : f.type.split('/')[0]))].join(', ') } : { act: 'message' });
  let read = null;
  try {
    await studio();
    // every request is read by the AI, typed or sent with files: the reading decides the box, the city, the pouch and the wrap
    if (list) {
      files = list;                                        // they go to the maker with the box
      const sent = [];
      for (const f of list) sent.push(await prepare(f));
      const r = await readFiles(sent, text || undefined);   // the words, if any, go with the files
      read = r.read || null;
      if (!read) turn_.failed = r.why === 'capped' ? 'You’ve used today’s reads. Try again tomorrow. Your files still go to the maker.' : r.why === 'off' ? 'I can’t read files right now. They’ll still go to the maker.' : 'I couldn’t read these files. They’ll still go to the maker.';
    } else {
      const r = await readText(text);
      read = r.read || null;
      if (!read) turn_.failed = r.why === 'capped' ? 'You’ve used today’s reads. Try again tomorrow.' : r.why === 'off' ? 'I can’t read messages right now. Try again in a moment.' : 'I couldn’t read that. Try again.';
    }
    if (read && at === visit) {
      turn_.said = readAs(read, list ? 'mm' : 'cm');
      turn_.what = read.what || null;
    }
  } catch (e) {
    turn_.failed = e.message || 'Something went wrong. Try again.';
  }
  if (at !== visit) return;                                // they moved to another task meanwhile
  turn_.busy = false; reading = false;
  if (at === visit && read) {
    const wr = read.wrap || null;                          // a wrap is only for rigid boxes
    if (wr) { need.wrap = wr; if (!need.made || need.made === 'rigid') { if (!turn_.said.includes(WRAP_LABEL[wr])) turn_.said.push(WRAP_LABEL[wr]); } }
    turn_.wrapKept = !!wr && !!need.made && need.made !== 'rigid';   // kept for when they pick rigid
    if (read.pouch && !turn_.said.includes('Pouches')) turn_.said.push('Pouches');
  }
  if (need.made) filter = need.made;
  const said_ = `${text} ${turn_.what || ''}`;
  if (at === visit) need.pouch = read?.pouch ? said_.toLowerCase() : need.made || need.design ? '' : need.pouch;
  working++;                                                   // counted until the ranking is back, so the list never flashes 0
  keep(); draw(); toLast();
  rankByBrief();                                               // the list re-orders once the server has scored it
}

/* ---------- tasks: each search, kept on this device ---------- */
/* the saved search that is open: this tab remembers it, and a new tab opens the last one */
const pointTo = id => { kept('suppliers.task', id); store('suppliers.lastTask', id); };
function keep() {
  if (!task) return;
  Object.assign(task, { need: structuredClone(need), turns: turns.filter(t => !t.busy), filter, at: Date.now() });
  tasks = [task, ...tasks.filter(t => t.id !== task.id)].slice(0, RECENT);
  store('suppliers.tasks', tasks);
  pointTo(task.id);
}
function push(t) {
  if (!task) task = { id: `${Date.now()}`, title: t.you };
  turns.push(t); if (turns.length > 8) turns.shift();
  shown = MAX_SHOWN; find = ''; $('search').value = '';
  keep(); draw(); toLast();
}
const toLast = () => [...$('thread').children].at(-1)?.scrollIntoView({ block: 'start' });
/* leave the task on screen; a reading still under way is dropped */
function leave() {
  turns.forEach(t => { if (t.busy) { t.busy = false; t.failed = 'Stopped.'; } });
  keep();
  visit++; reading = false; files = []; pendingFiles = []; drawPending(); find = ''; shown = MAX_SHOWN; $('say').value = $('search').value = '';
  $('app').classList.remove('open');
}
function newTask() {
  leave();
  task = null; turns = []; filter = 'all'; cityFilter = ''; semantic = null; semanticQ = null; pickedQ = null; Object.assign(need, structuredClone(BLANK));
  pointTo(null);
  draw(); window.scrollTo(0, 0);
}
function openTask(id) {
  const next = tasks.find(t => t.id === id);
  if (!next) return;
  leave();
  task = next; turns = structuredClone(next.turns || []); filter = next.filter || 'all';
  Object.assign(need, structuredClone(BLANK), next.need);
  pointTo(id);
  draw(); toLast();
  if (wordsOnly()) { working++; rankByBrief(); }                  // a saved search is ranked again: the ranking is not saved with it
}

/* ---------- drawing the thread ---------- */
const follow = (act, v, label) => `<button type="button" data-act="${act}" data-v="${v}">${label}</button>`;
/* starters fill the message box; the brand types the rest, and the AI reads it like any other message */
function followUps() {
  return '';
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
  if (t.busy) return '<p class="reading">Reading your message<span class="dots" aria-hidden="true"><i></i><i></i><i></i></span></p>';
  const nothing = !t.said.length && !t.quick;                // this message added nothing to their box
  const box = last ? known() : '';
  const price = /\b(price|prices|cost|rate|quote|how much)\b/i.test(t.you || '');
  const bt = t.understood?.box_types || [];
  const unlisted = bt.length > 0 && bt.every(b => b.fit === 'not a typical fit') && !need.made && !need.pouch && !price;   // the AI says none of our box kinds fit
  const wrapOnly = !need.made && !!need.wrap && !nothing && !price;   // a wrap with no box yet
  const odd = '';                                            // the AI reads every message; there is no word list to say what it missed
  let words = t.failed || (price ? 'Prices come from each maker’s own rate card, so none is shown here. Tap WhatsApp on a maker with your size and quantity to get their quote.'
    : wrapOnly ? 'Wrap noted. Tell me the box first, like “rigid box”, and the wrap will go with it.'
    : unlisted ? `We don’t list makers for that yet. We cover rigid boxes, mono cartons, corrugated boxes and pouches.`
    : t.wrapKept ? 'Wrap is for rigid boxes. I’ve kept it, so say “rigid box” and it goes with it.'
    : odd ? `I didn’t catch “${odd}”. Tell me what it’s made of, how many or the size, like “500 rigid magnetic boxes”.`
    : !nothing || !last ? ''
    : box ? 'Nothing new in that.'
    : 'Tell me what it’s made of, how many or the size, like “500 rigid magnetic boxes”.');
  if (nothing && box && !need.made && !need.pouch) words += ' Your box so far:';   // or what's listed reads as if it came from this message
  const note = words ? `<p>${esc(words)}</p>` : '';
  const read = readLine(t);                                  // what the AI made of their message or file
  if (!last) return `${read}${chips(t.said)}${note}`;
  if (wordsOnly() && lastTyped() === t) {                       // their words, which no box type names: what the AI read, then the closest makers
    if (t.failed) return `${read}<p>${esc(t.failed)}</p><h2 id="count">&nbsp;</h2>`;   // the AI could not read it: say so, no makers, no guess
    if (!t.understood) return `${read}<p class="finding">Finding manufacturers relevant to “${esc(t.what || t.you)}”…</p>`;
    if (!t.understood.summary && semanticQ?.key === briefText() && Object.keys(semanticQ.byQuery).length)
      return `${read}<p>No box type yet, so these are the makers closest to “${esc(t.what || t.you)}”. Name a box type to narrow them.</p>${debugQuery()}<h2 id="count">&nbsp;</h2>`;
    if (t.understood.summary) {                                  // what the box is for, then who we recommend for it
      const ranking = closestRows(true).length ? '' : `<p class="finding">Finding manufacturers relevant to “${esc(t.what || t.you)}”…</p>`;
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
  $('say').placeholder = turns.length ? 'Tell us more about your requirement' : 'Tell us what you need, like “500 mailer boxes” or “1,000 matte pouches”';
  $('say').rows = 2;
  growSay();
  if (lastTyped()?.understood && semanticQ?.key === briefText()) lastTyped().found = closestRows(true).length;
  $('thread').innerHTML = turns.map((t, i) => {
    const last = i === turns.length - 1;
    return `<div class="turn"><span class="who me">You<i aria-hidden="true">☺</i></span><p class="bubble">${esc(t.you)}</p>
      <div class="said"><span class="who"><i aria-hidden="true">✦</i>Manlink AI</span>${!last && !t.quick && !t.busy && t.understood ? earlier(t) : reply(t, last)}</div>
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
  past('history', tasks.slice(0, RECENT).map(t => `<button type="button" data-act="open" data-v="${t.id}" aria-current="${t.id === task?.id}"><b>${esc(t.title)}</b><span>${ago(t.at)}</span></button>`));
  $('projects').innerHTML = projects.length ? `<div class="past">${projects.slice(0, RECENT).map(p => `<button type="button" data-act="openProject" data-v="${p.id}"><b>${esc(p.title)}</b><span>${ago(p.at)}</span></button>`).join('')}</div>` : '';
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
/* the first screen shows the packaging types to search for, not makers: the makers appear once a brief is sent */
function rowsFor(kind) { peek = kind; }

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
/* ---------- the WhatsApp sheet: one frame. The saved projects sit on top, the new quote's six questions under them. A saved
   project chosen sends as it is; answers typed in the new quote send instead (and clear the choice). ---------- */
let quote = { kind: null, fields: [], values: {}, loaded: false };   // the questions for the maker's category, as the project page asks them
let CATS = [];                                             // the packaging categories (categories.json)
categories().then(list => { CATS = list; });
/* the questions follow what the buyer searched for: a pouch search asks the pouch questions and a box search the box
   questions, whichever category the maker's own listing gives (a maker with no types in its listing has no category) */
const categoryKey = id => need.pouch ? 'pouches' : need.made ? 'boxes' : (CATS.length && categoryOf(maker(id), CATS)?.key) || 'boxes';
/* a pouch the buyer named in the search (stand-up, flat, sachet) is the form's type, as a box kind is */
const POUCH_TYPE = { standup: ['stand-up', 'stand up', 'standup'], flat: ['flat'], sachet: ['sachet'] };
const typeFromSearch = kind => kind === 'boxes' ? BOX_TYPE[need.made] || null
  : kind === 'pouches' && need.pouch ? Object.keys(POUCH_TYPE).find(t => POUCH_TYPE[t].some(w => norm(need.pouch).includes(w))) || null : null;
const quoteAnswered = () => quote.fields.length > 0 && requiredDone(quote.fields, quote.values);   // what goes in it, and how many
const pickedProject = () => projects.find(p => p.id === chosenProj) || null;
/* a saved project's questions and answers go into the form, so they can be read or changed there */
const fillFrom = p => { if (p) quote = { ...quote, kind: p.kind, type: p.type || null, fields: p.fields, values: { ...p.values } }; };
/* what the search already read from the message goes into the form: quantity, size, print and box type. An answer typed
   in the form is kept; what goes in it is not in the search, so it stays for the buyer to write */
const norm = s => String(s).toLowerCase().replace('color', 'colour');
const PRINT_WORDS = { none: ['no print'], logo: ['logo'], full: ['full colour'] };
function fromSearch(fields, category) {
  const values = {}, kind = category === 'boxes' && need.made && KINDS[need.made] ? norm(KINDS[need.made].label) : '';
  const print = need.print ? PRINT_WORDS[need.print] || [] : [];
  for (const f of fields) {
    if (f.key === 'qty' && +need.qty >= 1) values.qty = need.qty;
    else if (f.type === 'dimensions' && !values[f.key] && sizeOk()) values[f.key] = { dims: [...need.size], unit: need.unit };
    else if (f.type === 'choice' && f.options && !values[f.key]) {
      const hit = f.options.find(o => print.some(w => norm(o).includes(w))) || (kind && f.options.find(o => norm(o).includes(kind)));
      if (hit) values[f.key] = hit;
    }
  }
  return values;
}
/* the form starts with what the search read, unless a saved project's answers are already in it */
const seedForm = () => { if (!pickedProject()) quote = { ...quote, values: { ...fromSearch(quote.fields, quote.kind), ...quote.values } }; };
/* a new answer means a new quote: any saved project chosen is cleared, without redrawing the field being typed in */
function newAnswer() {
  if (!chosenProj) return;
  chosenProj = null; chosenFiles = [];
  $('need').querySelectorAll('.proj-card[aria-pressed="true"]').forEach(c => c.setAttribute('aria-pressed', 'false'));
}
function footer(url) {
  if (url) return `<a class="btn" href="${esc(url)}" target="_blank" rel="noopener" data-act="openedWhatsApp">${WA_ICON}Open WhatsApp</a>`;
  if (pickedProject()) {
    return `<button type="button" class="btn" data-act="send" ${sending ? 'disabled' : ''}>${WA_ICON}${sending ? 'Adding your details…' : 'Open WhatsApp'}</button>`;
  }
  const ok = quoteAnswered() && !sending;
  return `<button type="button" class="btn" data-act="send" ${ok ? '' : 'disabled'}>${WA_ICON}${sending ? 'Adding your details…' : 'Save and share on WhatsApp'}</button>`
    + (ok || sending ? '' : '<p class="small muted">Choose a saved project, or answer what goes in it and how many.</p>');
}
/* a box kind the maker was searched for is its form type: rigid, corrugated, or carton = monocarton */
const BOX_TYPE = { rigid: 'rigid', corrugated: 'corrugated', carton: 'monocarton' };
/* the type step: the buyer taps a type, and its questions come in (a kind with types needs one) */
const typeRowOf = () => !quote.types?.length ? '' : `<div class="pj-field"><span class="pj-label">Type <abbr class="pj-req" title="Required">*</abbr></span><div class="seg">${quote.types.map(t => `<button type="button" aria-pressed="${quote.type === t.key}" data-qtype="${esc(t.key)}">${esc(t.label)}</button>`).join('')}</div>${quote.type ? '' : '<p class="pj-note">Choose a type to see its questions.</p>'}</div>`;
const quoteBody = () => !quote.loaded
  ? `<p class="pj-note">Writing the questions…</p><div class="pj-skel" aria-hidden="true"><i></i><i></i><i></i></div>`
  : `<div class="asked">${typeRowOf()}<p class="pj-note">Manufacturers reply faster to a well-written specification. Give the details below as clearly as you can.</p>${quote.fields.map((f, i) => fieldHtml(f, quote.values, i)).join('')}
      <label class="file-add"><input type="file" data-quote-files multiple accept="application/pdf,image/*,video/*"><b>+ Add a design or picture</b><span>Drop here or choose. Up to 4 files, 18 MB each.</span></label>
      ${files.length ? `<ul class="file-list">${files.map((f, i) => `<li><span>${esc(f.name)}</span><button type="button" data-act="dropQuoteFile" data-v="${i}" aria-label="Remove ${esc(f.name)}">×</button></li>`).join('')}</ul>` : ''}
      </div>`;
function sheet() {
  const box = $('need'), { m } = listed.get(who) || { m: maker(who) };   // a profile opened from its link is not in the list
  const head = `<div class="ask-h"><div><span class="small muted">Send project details</span><b>${esc(m.name)}</b></div><button type="button" class="x" data-act="closeAsk" aria-label="Close">✕</button></div>`;
  const top = box.querySelector('.ask-body')?.scrollTop || 0;
  const saved = projects.length ? `<section class="sec"><h3>Saved projects</h3>${savedList()}</section><div class="or-line"><span>or start a new quote</span></div>` : '';
  box.innerHTML = `${head}<div class="ask-body">${saved}${quoteBody()}</div><div class="ask-f">${footer()}</div>`;
  box.querySelector('.ask-body').scrollTop = top;
}
const $sheet = () => $('need');
$sheet().addEventListener('click', e => {
  const c = e.target.closest('[data-choice]'), u = e.target.closest('[data-unit]'), m = e.target.closest('[data-multi]'), ty = e.target.closest('[data-qtype]');
  if (c) { newAnswer(); quote.values[c.dataset.choice] = c.dataset.v; sheet(); }
  else if (ty) { newAnswer(); quote = { ...quote, type: ty.dataset.qtype, fields: [], loaded: false }; loadQuote(quote.kind, who); sheet(); }
  else if (m) { newAnswer(); const cur = Array.isArray(quote.values[m.dataset.multi]) ? quote.values[m.dataset.multi] : []; const v = m.dataset.v; quote.values[m.dataset.multi] = cur.includes(v) ? cur.filter(x => x !== v) : [...cur, v]; sheet(); }
  else if (u) { newAnswer(); const cur = quote.values[u.dataset.unit] || { dims: ['', '', ''] }; quote.values[u.dataset.unit] = { dims: cur.dims, unit: u.dataset.v }; sheet(); }
});
$sheet().addEventListener('change', e => {
  const t = e.target;
  if (t.tagName === 'SELECT' && t.dataset.val !== undefined) { quote.values[t.dataset.val] = t.value; newAnswer(); $sheet().querySelector('.ask-f').innerHTML = footer(); }
});
$sheet().addEventListener('input', e => {
  const t = e.target;
  if (t.dataset.dim !== undefined) { const cur = quote.values[t.dataset.dim] || { dims: ['', '', ''], unit: 'in' }; const dims = [...cur.dims]; dims[+t.dataset.i] = t.value; quote.values[t.dataset.dim] = { dims, unit: cur.unit }; }
  else if (t.dataset.val !== undefined) quote.values[t.dataset.val] = t.value;
  else return;
  newAnswer();
  $sheet().querySelector('.ask-f').innerHTML = footer();
});
$sheet().addEventListener('change', e => {
  const t = e.target;
  if (t.dataset.quoteFiles === undefined) return;
  const add = [...t.files];
  t.value = '';
  if (!add.length) return;
  const problem = fitProblem(files, add);
  if (problem) return toast(problem);
  newAnswer();
  files = [...files, ...add];
  sheet();
});

/* redraw keeps the add-ons list open while several are ticked */
function redraw() {
  const open = !!$('need').querySelector('details.drop[open]');
  keep(); sheet();
  if (open) { const d = $('need').querySelector('details.drop'); if (d) d.open = true; }
}
/* typed fields only update the button and what's still needed, so the field being typed in stays */
const typed = () => { keep(); point(); $('need').querySelector('.ask-f').innerHTML = footer(); };

/* the questions for the maker's category; for a kind with types, the type: the buyer's tap, else a saved project's, else the box kind searched for */
async function loadQuote(kind, id) {
  const types = await typesOfKind(kind), saved = pickedProject();
  const want = [quote.type, saved?.type, typeFromSearch(kind)].find(t => t && types.some(x => x.key === t)) || null;
  const fields = types.length && !want ? [] : await fieldsFor(kind, want);
  if (quote.kind !== kind) return;                                            // another category was chosen meanwhile
  const useSaved = !!saved && (saved.type || null) === want;
  quote = { ...quote, types, type: want, fields: useSaved ? saved.fields : fields, loaded: true };
  seedForm(); if (who === id && $('need').open) sheet();
}
function ask(id) {
  who = id; sending = false; pointing = false; went = false;
  // a new quote is the default; a saved project is one tap away, with the newest chosen when it is opened
  const kind = categoryKey(id);
  if (quote.kind !== kind) quote = { kind, types: [], type: null, fields: [], values: {}, loaded: false };   // another category: its own questions
  chosenProj = projects[0]?.id || null; chosenFiles = [];
  if (chosenProj) getFiles(chosenProj).then(list => { chosenFiles = list; });
  fillFrom(pickedProject()); seedForm();
  if ($('profile').open) $('profile').close();
  sheet(); $('need').showModal();
  if (!quote.loaded) loadQuote(kind, id);
}

/* for the admin page: what was still unanswered when WhatsApp didn't open. The question's name only, never an answer */
const unanswered = () => missing().map(([k]) => k).join(' ');
function leftPanel() {
  if (went || sending) return;                               // they reached WhatsApp, or are on their way
  went = true;                                               // once for each time the panel is opened
  track('find_click', { act: 'left', v: unanswered() });
}

/* ---------- the message ---------- */
/* the new quote's answers, as the message's lines */
const quoteRows = () => [...(quote.type ? [['Type', quote.types.find(t => t.key === quote.type)?.label]] : []), ...quote.fields.map(f => [f.label, valueText(f, quote.values[f.key])])].filter(([, v]) => v).slice(0, 20);
/* a saved project's answers, as the message's lines: the same words the project page shows */
function projectRows() {
  const rows = projects.filter(p => p.id === chosenProj).flatMap(p => [['Saved project', p.title],
    ...p.fields.map(f => [f.label, valueText(f, p.values?.[f.key])]).filter(([, v]) => v)]);
  return rows.slice(0, 20);
}
let savedKey = '';
/* the new quote, kept as a project on this device before its message goes to the maker (once per set of answers) */
function saveQuote() {
  const key = JSON.stringify([quote.fields.map(f => f.key), quote.values, files.map(f => [f.name, f.size])]);
  if (key === savedKey) return;
  savedKey = key;
  const id = String(Date.now()), values = { ...quote.values };
  const word = quote.fields.find(f => (f.type === 'text' || f.type === 'choice') && valueText(f, values[f.key]));
  const qty = quote.fields.find(f => f.type === 'number' && +values[f.key] > 0);
  const kind = quote.kind || 'boxes', label = CATS.find(c => c.key === kind)?.label || 'Packaging';
  const rec = { id, kind, other: '', fields: quote.fields, values, at: Date.now(), files: files.length,
    title: [label, word && valueText(word, values[word.key]), qty && `${fmt(+values[qty.key])} pcs`].filter(Boolean).join(' · ') };
  projects = [rec, ...projects].slice(0, RECENT);
  store('suppliers.projects', projects);
  setFiles(id, [...files]).catch(() => {});
  drawSide();
  toast('Project saved on this device');
}
/* a saved project as a card to choose from: its title, its first answers, its files */
const projectSummary = p => p.fields.map(f => valueText(f, p.values?.[f.key])).filter(Boolean).slice(0, 3).join(' · ');
function savedList() {
  return `<div class="saved-list">${projects.map(p => `<button type="button" class="proj-card" data-act="pickProject" data-v="${esc(p.id)}" aria-pressed="${chosenProj === p.id}">
      <b>${esc(p.title)}</b>${projectSummary(p) ? `<span>${esc(projectSummary(p))}</span>` : ''}<small>${p.files ? `${p.files} file${p.files === 1 ? '' : 's'} to send` : 'No files'}</small><i aria-hidden="true">✓</i>
    </button>`).join('')}</div>`;
}
async function pickProject(id) {
  if (chosenProj === id) { chosenProj = null; chosenFiles = []; sheet(); return; }
  chosenProj = id; chosenFiles = await getFiles(id);
  fillFrom(pickedProject());
  sheet();
}
function send() {
  if (sending) return;
  const usingProject = !!pickedProject();
  if (!usingProject) {
    if (!quoteAnswered()) return toast('Choose a saved project, or answer what goes in it and how many');
    saveQuote();
  }
  const m = maker(who), said = usingProject ? projectRows() : quoteRows(), mine = usingProject ? [...chosenFiles] : [...files];
  const key = JSON.stringify([said, mine.map(f => [f.name, f.size])]);
  const write = link => `https://wa.me/91${m.whatsapp}?text=${encodeURIComponent([`Hi ${m.name} team, I found you on ${HERE}`, usingProject ? 'I’d like a quote for my packaging project:' : 'I’d like a quote for my packaging:',
    ...said.map(([k, v]) => `• ${k}: ${v}`), 'Please share your rate per unit, any die or set-up charge, your minimum order and lead time.'].join('\n')
    + (link ? `\n\nAll my details${mine.length && !link.missed ? ', files' : ''}: ${link.url}` : ''))}`;
  const done = () => reached('whatsapp', m.id);
  const made = shared(key);
  if (made) { window.open(write(made), '_blank', 'noopener'); done(); return; }
  // the tab opens on this tap, so the browser lets it through; it goes to WhatsApp once the link is ready
  const tab = window.open('', '_blank');
  if (tab) { tab.opener = null; tab.document.title = 'WhatsApp'; tab.document.body.textContent = 'Adding your details…'; }
  const at = who;
  sending = true; $('need').querySelector('.ask-f').innerHTML = footer();
  share(key, { rows: said, words: [] }, mine).catch(() => null).then(link => {
    sending = false;
    const url = write(link);
    if (link?.missed) toast('Some files didn’t fit the link. Send them in the chat');
    if (!link) toast('Couldn’t add the link. Your details are in the message');
    if (tab) { tab.location.replace(url); done(); }
    if (who !== at || !$('need').open) return;
    $('need').querySelector('.ask-f').innerHTML = footer();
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
  addProject: () => { location.href = '/project/'; },
  openProject: id => { location.href = `/project/?id=${encodeURIComponent(id)}`; },
  open: openTask,
  try: v => hear(v),
  tab: v => rowsFor(peek === v ? 'all' : v),            // a second tap on the same box shows every maker again
  upload: () => $('upload').click(),
  dropFile: v => { pendingFiles = pendingFiles.filter((_, i) => i !== +v); drawPending(); },
  more: () => { shown += MAX_SHOWN; drawList(); },
  profile: v => showProfile(+v),
  ptab: v => $('profile').querySelector(`#${v}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' }),
  capfam: i => { const box = $('profile'); box.querySelectorAll('.capfam').forEach(el => { el.hidden = el.id !== `cap-${i}`; }); box.querySelectorAll('.capsel button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.v === String(i)))); },
  closeProfile: () => $('profile').close(),
  copyLink: v => copyLink(maker(+v)),
  query: v => { const all = searchTexts(), cur = picked(), next = cur.includes(v) ? cur.filter(x => x !== v) : [...cur, v];
    if (!next.length) return;                                    // at least one query stays on
    pickedQ = next; shown = MAX_SHOWN; drawList(); },
  ask: v => ask(+v),
  closeAsk: () => $('need').close(),
  starter: v => { const box = $('say'); box.value = v; box.focus(); box.setSelectionRange(v.length, v.length); },
  made: v => { need.made = v; need.design = null; allDesigns = false; redraw(); },
  design: v => { need.design = v; redraw(); },
  allDesigns: () => { allDesigns = !allDesigns; redraw(); },
  unit: v => { need.unit = v; redraw(); },
  print: v => { need.print = v; redraw(); },
  usage: v => { need.usage = need.usage === v ? null : v; redraw(); },
  addon: v => { const [k, x] = v.split(':'); need[k] = need[k].includes(x) ? need[k].filter(y => y !== x) : [...need[k], x]; redraw(); },
  pickProject,
  dropQuoteFile: v => { files = files.filter((_, i) => i !== +v); sheet(); },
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
// “Search makers” opens the all manufacturers page, where the search and filters are
document.addEventListener('click', e => { if (e.target.closest?.('#search')) location.href = '/manufacturers/'; });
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
  if (t.id === 'citypick') { cityFilter = t.value; shown = MAX_SHOWN; return drawList(); }
  if (t.id === 'upload') { const picked = [...t.files]; t.value = ''; if (picked.length) addPending(picked); }
  if (t.dataset.files !== undefined) {
    files = [...t.files].slice(0, MAX_FILES);
    if (t.files.length > MAX_FILES) toast(`Up to ${MAX_FILES} files`);
    moreOpen = true; redraw();
  }
});
/* a picked file waits in the composer until the brand writes a message and clicks Find makers */
function addPending(list) {
  if (list.length > MAX_FILES) return toast(`Up to ${MAX_FILES} files`);
  pendingFiles = list;
  drawPending();
  $('say').focus();
}
function drawPending() {
  const el = $('pending');
  if (!el) return;
  el.hidden = !pendingFiles.length;
  el.innerHTML = pendingFiles.map((f, i) => `<span>${esc(f.name)} <button type="button" data-act="dropFile" data-v="${i}" aria-label="Remove ${esc(f.name)}">×</button></span>`).join('');
}
$('composer').addEventListener('submit', e => {
  e.preventDefault();
  if (reading) return;
  const text = $('say').value.trim(), list = pendingFiles;
  if (!text && !list.length) return;
  $('say').value = '';
  growSay();
  pendingFiles = [];
  drawPending();
  hear(text, list.length ? list : null);
});
$('say').addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('composer').requestSubmit(); } });
/* the message box grows with what is typed, up to about a third of the screen, so a long brief stays in view */
function growSay() {
  const box = $('say');
  box.style.height = 'auto';
  box.style.height = `${Math.min(innerHeight * 0.36, box.scrollHeight)}px`;
}
$('say').addEventListener('input', growSay);
$('need').addEventListener('toggle', e => { if (e.target.classList?.contains('more')) moreOpen = e.target.open; }, true);
$('need').addEventListener('close', () => { leftPanel(); if (turns.length && !reading) draw(); });
addEventListener('pagehide', () => { if ($('need').open) { leftPanel(); sendNow(); } });     // or the page is closed on it
for (const id of ['need', 'profile']) $(id).addEventListener('click', e => { if (e.target === e.currentTarget) e.currentTarget.close(); });
$('profile').addEventListener('close', () => setMakerParam(null));
document.addEventListener('error', e => { if (e.target.closest?.('.shots')) e.target.parentElement.remove(); }, true);

try {
  trackVisit();                                              // before the list: leaving while it loads is a visit too
  await loadMakers('/manufacturers/makers-list.json');
  for (const el of document.querySelectorAll('[data-count]')) el.textContent = fitting(el.dataset.count).length;
  rowsFor('all');
  for (const el of document.querySelectorAll('[data-kind]')) el.append(drawBox(...KIND_ART[el.dataset.kind], { colour: 'kraft', sw: 1.3 }));
  const last = kept('suppliers.task') || store('suppliers.lastTask');   // a new tab has no session yet: the last search still opens
  const same = asked in KINDS && tasks.find(t => t.title === askFor(asked));
  if (same) openTask(same.id);                               // a reload of such a link doesn't start another task
  else if (asked in KINDS) ACT.filter(asked);                // a link that names the kind opens on those makers
  else if (tasks.some(t => t.id === last)) openTask(last);
  else draw();
  const linked = new URLSearchParams(location.search).get('maker');       // a maker's profile link opens its profile
  const linkedMaker = linked && every().find(m => slugOf(m) === linked);
  if (linkedMaker) showProfile(linkedMaker.id);
  if (location.hash === '#ask') $('say')?.focus();                          // the menu's Packaging finder starts at the message box
} catch {
  Object.assign($('failed'), { hidden: false, textContent: 'Couldn’t load the list. Reload the page.' });
}
