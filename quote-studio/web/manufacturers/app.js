/* Find manufacturers by filter (/manufacturers/): a rail of filters on the left, the manufacturers that match on the right.
   The maker data is makers-all.json beside this page; the card is shared/maker-card.js. Filters inside a group are OR (any packaging type, any city);
   across groups they are AND. The packaging types come from web/shared/categories.json: to add a category, add it
   there with the key the maker data uses; its filter appears once at least one maker has it. */
import { esc } from '/shared/util.js';
import { fmt } from '/find/model.js';
import { typesOf, WA_ICON } from '/find/card.js';
import { makerCard } from '/shared/maker-card.js';
import { categories } from '/shared/categories.js';

const $ = id => document.getElementById(id);
// the name opens the profile, as on the directory home
document.addEventListener('click', e => {
  const b = e.target.closest('button[data-act="profile"]');
  const m = b && all.find(x => String(x.id) === b.dataset.v);
  if (m) location.href = profileOf(m);
});

// every packaging type of every category (categories.json); a filter shows only when at least one maker has that type
let PACK_TYPES = [];
let PACK_LABEL = {};
const CITIES = ['Bengaluru', 'Mumbai', 'Delhi NCR'];
const CERTS = ['Food-grade', 'ISO', 'FSC'];
const ORDER = [['100', 'Up to 100 pieces'], ['500', 'Up to 500 pieces'], ['1000', 'Up to 1,000 pieces'], ['10000', 'Up to 10,000 pieces']];
const RATING = [['4', '4.0 and above'], ['4.5', '4.5 and above']];
const STAFF = ['Upto 10 People', '11 to 25 People', '26 to 50 People', '51 to 100 People', '101 to 500 People'];
const PAGE = 50;                                                  // makers per page on this filter list

const state = { type: new Set(), city: new Set(), cert: new Set(), staff: new Set(), order: '', rating: '', q: '', sort: 'rating' };
let all = [], shown = PAGE;

/* the filters are in the address, so a shortlist can be sent on: the page's settings, and ad tags (which it ignores) */
const TRACKING = /^(utm_[a-z_]+|gclid|fbclid|msclkid)$/;
const SORTS = ['rating', 'moq', 'name'];
function readUrl() {
  const p = new URLSearchParams(location.search);
  for (const v of p.getAll('type')) if (v in PACK_LABEL) state.type.add(v);      // a type the packaging list does not have is ignored
  for (const v of p.getAll('city')) if (CITIES.includes(v)) state.city.add(v);
  for (const v of p.getAll('cert')) state.cert.add(v);
  for (const v of p.getAll('staff')) state.staff.add(v);
  if (ORDER.some(([v]) => v === p.get('order'))) state.order = p.get('order');
  if (RATING.some(([v]) => v === p.get('rating'))) state.rating = p.get('rating');
  if (p.get('q')) state.q = p.get('q').slice(0, 80);
  if (SORTS.includes(p.get('sort'))) state.sort = p.get('sort');
}
function syncUrl() {
  const u = new URL(location.href), ads = [...u.searchParams].filter(([k]) => TRACKING.test(k));
  u.search = '';
  for (const [k, v] of ads) u.searchParams.append(k, v);
  for (const g of ['type', 'city', 'cert', 'staff']) for (const v of state[g]) u.searchParams.append(g, v);
  if (state.order) u.searchParams.set('order', state.order);
  if (state.rating) u.searchParams.set('rating', state.rating);
  if (state.q.trim()) u.searchParams.set('q', state.q.trim());
  if (state.sort !== 'rating') u.searchParams.set('sort', state.sort);
  history.replaceState(null, '', u);
}

/* a certificate counts only when the listing states it: "(claimed)", tax and registration numbers do not count */
const stated = x => !/claimed|udyam|gstin/i.test(x);
const hasCert = (m, c) => (m.certs || []).some(x => stated(x) && (x === c || (c === 'ISO' && /^ISO\b/.test(x))));
/* the minimum order: the listing's own figure when it has one, else the smallest figure for the packaging types it makes */
function minOrder(m) {
  if (m.moq?.v != null) return { v: m.moq.v, stated: !!m.moq.stated };
  const figs = Object.values(m.types || {}).filter(t => t?.v != null);
  if (!figs.length) return null;
  const f = figs.find(t => t.stated) || figs.reduce((a, b) => (b.v < a.v ? b : a));
  return { v: f.v, stated: !!f.stated };
}

function matches(m) {
  const q = state.q.trim().toLowerCase();
  if (q && !`${m.name} ${m.area || ''} ${m.city || ''}`.toLowerCase().includes(q)) return false;
  if (state.type.size && ![...state.type].some(k => k in (m.types || {}))) return false;
  if (state.city.size && !state.city.has(m.city)) return false;
  if (state.cert.size && ![...state.cert].every(c => hasCert(m, c))) return false;
  if (state.staff.size && !state.staff.has(m.details?.staff)) return false;
  if (state.order) { const o = minOrder(m); if (!o || o.v > +state.order) return false; }
  if (state.rating && (!m.rating || m.rating < +state.rating)) return false;
  return true;
}
function sorted(rows) {
  const moq = m => minOrder(m)?.v ?? Infinity;
  return rows.sort((a, b) => state.sort === 'name' ? a.name.localeCompare(b.name)
    : state.sort === 'moq' ? moq(a) - moq(b)
    : (b.rating || 0) - (a.rating || 0) || (b.reviews || 0) - (a.reviews || 0) || a.name.localeCompare(b.name));
}

/* the filter rail: each option shows how many makers have it */
function buildRail() {
  const count = test => all.filter(test).length;
  const type = ([v, l]) => `<label><input type="checkbox" data-g="type" value="${v}"${state.type.has(v) ? ' checked' : ''}><span>${esc(l)}</span><em>${count(m => v in (m.types || {}))}</em></label>`;
  const city = c => `<label><input type="checkbox" data-g="city" value="${esc(c)}"${state.city.has(c) ? ' checked' : ''}><span>${esc(c)}</span><em>${count(m => m.city === c)}</em></label>`;
  const cert = c => `<label><input type="checkbox" data-g="cert" value="${esc(c)}"${state.cert.has(c) ? ' checked' : ''}><span>${esc(c)}</span><em>${count(m => hasCert(m, c))}</em></label>`;
  const staff = s => `<label><input type="checkbox" data-g="staff" value="${esc(s)}"${state.staff.has(s) ? ' checked' : ''}><span>${esc(s)}</span><em>${count(m => m.details?.staff === s)}</em></label>`;
  const radio = (g, v, label, on) => `<label><input type="radio" name="${g}" data-g="${g}" value="${v}"${on === v ? ' checked' : ''}><span>${esc(label)}</span></label>`;
  $('rail').innerHTML = `
    <div class="mf-search"><input type="search" id="q" placeholder="Name or area" value="${esc(state.q)}" aria-label="Search by name or area"></div>
    <fieldset><legend>Packaging type</legend>${PACK_TYPES.filter(([v]) => count(m => v in (m.types || {})) > 0).map(type).join('')}</fieldset>
    <fieldset><legend>City</legend>${CITIES.map(city).join('')}</fieldset>
    <fieldset><legend>Minimum order</legend>${[['', 'Any'], ...ORDER].map(([v, l]) => radio('order', v, l, state.order)).join('')}</fieldset>
    <fieldset><legend>Certified</legend>${CERTS.map(cert).join('')}</fieldset>
    <fieldset><legend>Rating</legend>${[['', 'Any'], ...RATING].map(([v, l]) => radio('rating', v, l, state.rating)).join('')}</fieldset>
    <fieldset><legend>Team size</legend>${STAFF.map(staff).join('')}</fieldset>
    <button type="button" class="btn ghost mf-clear" id="clear">Clear all filters</button>`;
}

const LABEL = { type: v => PACK_LABEL[v], city: v => v, cert: v => v, staff: v => v };
function chips() {
  const out = [];
  for (const g of ['type', 'city', 'cert', 'staff']) for (const v of state[g]) out.push([g, v, LABEL[g](v)]);
  if (state.order) out.push(['order', '', `Up to ${fmt(state.order)} pieces`]);
  if (state.rating) out.push(['rating', '', `${state.rating}+ rating`]);
  if (state.q.trim()) out.push(['q', '', `“${state.q.trim()}”`]);
  $('chips').innerHTML = out.map(([g, v, label]) => `<button type="button" class="mf-chip" data-unset="${g}" data-v="${esc(v)}">${esc(label)} <span aria-hidden="true">×</span></button>`).join('');
}

/* a maker's number is 10 digits and wa.me needs the country code; the opening message says where the buyer found them */
const waLink = m => `https://wa.me/91${String(m.whatsapp).replace(/\D/g, '').slice(-10)}?text=${encodeURIComponent(`Hi ${m.name} team, I found you on ${location.host.replace(/^www\./, '')} and would like a packaging quote.`)}`;
/* a maker's profile is on the directory home (manlink.in): ?maker=<name and city> opens it */
const slug = m => `${m.name} ${m.city}`.normalize('NFKD').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const profileOf = m => `https://manlink.in/?maker=${slug(m)}`;
/* the card with its WhatsApp button and its profile */
function card(m) {
  const contact = m.whatsapp ? `<a class="btn sm wa" href="${esc(waLink(m))}" target="_blank" rel="noopener">${WA_ICON}WhatsApp</a>` : '';
  return makerCard({ m, moq: minOrder(m), types: typesOf(m, { types: [] }), contact, link: profileOf(m) });
}

/* on phones the rail is hidden behind the Filters button: the button says how many filters are on */
function filterButton() {
  const open = $('rail').classList.contains('open');
  const n = state.type.size + state.city.size + state.cert.size + state.staff.size + (state.order ? 1 : 0) + (state.rating ? 1 : 0) + (state.q.trim() ? 1 : 0);
  $('filterBtn').setAttribute('aria-expanded', String(open));
  $('filterBtn').textContent = open ? 'Hide filters' : `Filters${n ? ` (${n})` : ''}`;
}

function render() {
  const rows = sorted(all.filter(matches));
  const where = state.city.size ? [...state.city].join(', ') : 'Bengaluru, Mumbai and Delhi NCR';
  $('count').textContent = rows.length
    ? `${fmt(rows.length)} maker${rows.length === 1 ? '' : 's'} with a packaging type in ${where}`
    : 'No maker matches these filters';
  filterButton();
  chips();
  syncUrl();                                                 // the address always names the shortlist
  $('list').innerHTML = rows.slice(0, shown).map(card).join('');
  $('more').hidden = rows.length <= shown;
}

function changed(e) {
  const t = e.target;
  if (!t.dataset.g) return;
  const g = t.dataset.g;
  if (g === 'order' || g === 'rating') state[g] = t.value;
  else if (t.checked) state[g].add(t.value); else state[g].delete(t.value);
  shown = PAGE; render();
}

async function start() {
  try {
    // the same makers as the finder's 'Makers with a box type' (backend/manufacturer_pages.py _boxes): at least one packaging type
    all = (await (await fetch('/manufacturers/makers-all.json')).json()).makers.filter(m => Object.keys(m.types || {}).length);
    PACK_TYPES = (await categories()).flatMap(c => c.types.map(t => [t.key, t.label]));
    PACK_LABEL = Object.fromEntries(PACK_TYPES);
  } catch {
    $('failed').hidden = false; $('count').textContent = '';
    return;
  }
  readUrl(); $('sort').value = state.sort;
  buildRail(); render();
  $('rail').addEventListener('change', changed);
  $('rail').addEventListener('input', e => { if (e.target.id === 'q') { state.q = e.target.value; shown = PAGE; render(); } });
  $('rail').addEventListener('click', e => { if (e.target.id === 'clear') { Object.assign(state, { type: new Set(), city: new Set(), cert: new Set(), staff: new Set(), order: '', rating: '', q: '' }); buildRail(); shown = PAGE; render(); } });
  $('chips').addEventListener('click', e => {
    const b = e.target.closest('[data-unset]'); if (!b) return;
    const g = b.dataset.unset;
    if (g === 'order' || g === 'rating') state[g] = ''; else if (g === 'q') state.q = ''; else state[g].delete(b.dataset.v);
    buildRail(); shown = PAGE; render();
  });
  $('filterBtn').addEventListener('click', () => { $('rail').classList.toggle('open'); filterButton(); });
  $('sort').addEventListener('change', e => { state.sort = e.target.value; render(); });
  $('more').addEventListener('click', () => { shown += PAGE; render(); });
}
start();
