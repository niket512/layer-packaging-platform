/* Find manufacturers by filter (/manufacturers/): a rail of filters on the left, the manufacturers that match on the right.
   The same maker data as /suppliers/. Filters inside a group are OR (any box type, any city); across groups they are AND. */
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = n => Number(n).toLocaleString('en-IN');

const BOXES = [['rigid', 'Rigid boxes'], ['mailer', 'Mailer boxes'], ['shipping', 'Shipping cartons'], ['mono', 'Mono cartons'],
  ['die_cut', 'Die-cut boxes'], ['tray_sleeve', 'Trays or sleeves'], ['inserts', 'Inserts'], ['food', 'Food boxes'],
  ['paper_bag', 'Paper bags'], ['paper_tube', 'Paper tubes']];
const BOX_LABEL = Object.fromEntries(BOXES);
const CITIES = ['Bengaluru', 'Mumbai', 'Delhi NCR'];
const CERTS = ['Food-grade', 'ISO', 'FSC'];
const ORDER = [['100', 'Up to 100 pieces'], ['500', 'Up to 500 pieces'], ['1000', 'Up to 1,000 pieces'], ['10000', 'Up to 10,000 pieces']];
const RATING = [['4', '4.0 and above'], ['4.5', '4.5 and above']];
const STAFF = ['Upto 10 People', '11 to 25 People', '26 to 50 People', '51 to 100 People', '101 to 500 People'];
const PAGE = 24;

const state = { box: new Set(), city: new Set(), cert: new Set(), staff: new Set(), order: '', rating: '', q: '', sort: 'rating' };
let all = [], shown = PAGE;

/* a certificate counts only when the listing states it: "(claimed)", tax and registration numbers do not count */
const stated = x => !/claimed|udyam|gstin/i.test(x);
const hasCert = (m, c) => (m.certs || []).some(x => stated(x) && (x === c || (c === 'ISO' && /^ISO\b/.test(x))));
/* the minimum order: the listing's own figure when it has one, else the smallest figure for the box types it makes */
function minOrder(m) {
  if (m.moq?.v != null) return { v: m.moq.v, stated: !!m.moq.stated };
  const figs = Object.values(m.types || {}).filter(t => t?.v != null);
  if (!figs.length) return null;
  const f = figs.find(t => t.stated) || figs.reduce((a, b) => (b.v < a.v ? b : a));
  return { v: f.v, stated: !!f.stated };
}
const slug = m => `${m.name} ${m.city}`.normalize('NFKD').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

function matches(m) {
  const q = state.q.trim().toLowerCase();
  if (q && !`${m.name} ${m.area || ''} ${m.city || ''}`.toLowerCase().includes(q)) return false;
  if (state.box.size && ![...state.box].some(k => k in (m.types || {}))) return false;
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
  const box = (v, label) => `<label><input type="checkbox" data-g="box" value="${v}"${state.box.has(v) ? ' checked' : ''}><span>${esc(label)}</span><em>${count(m => v in (m.types || {}))}</em></label>`;
  const city = c => `<label><input type="checkbox" data-g="city" value="${esc(c)}"${state.city.has(c) ? ' checked' : ''}><span>${esc(c)}</span><em>${count(m => m.city === c)}</em></label>`;
  const cert = c => `<label><input type="checkbox" data-g="cert" value="${esc(c)}"${state.cert.has(c) ? ' checked' : ''}><span>${esc(c)}</span><em>${count(m => hasCert(m, c))}</em></label>`;
  const staff = s => `<label><input type="checkbox" data-g="staff" value="${esc(s)}"${state.staff.has(s) ? ' checked' : ''}><span>${esc(s)}</span><em>${count(m => m.details?.staff === s)}</em></label>`;
  const radio = (g, v, label, on) => `<label><input type="radio" name="${g}" data-g="${g}" value="${v}"${on === v ? ' checked' : ''}><span>${esc(label)}</span></label>`;
  $('rail').innerHTML = `
    <div class="search"><input type="search" id="q" placeholder="Name or area" value="${esc(state.q)}" aria-label="Search by name or area"></div>
    <fieldset><legend>Box type</legend>${BOXES.map(([v, l]) => box(v, l)).join('')}</fieldset>
    <fieldset><legend>City</legend>${CITIES.map(city).join('')}</fieldset>
    <fieldset><legend>Minimum order</legend>${[['', 'Any'], ...ORDER].map(([v, l]) => radio('order', v, l, state.order)).join('')}</fieldset>
    <fieldset><legend>Certified</legend>${CERTS.map(cert).join('')}</fieldset>
    <fieldset><legend>Rating</legend>${[['', 'Any'], ...RATING].map(([v, l]) => radio('rating', v, l, state.rating)).join('')}</fieldset>
    <fieldset><legend>Team size</legend>${STAFF.map(staff).join('')}</fieldset>
    <button type="button" class="btn ghost clear" id="clear">Clear all filters</button>`;
}

const LABEL = { box: v => BOX_LABEL[v], city: v => v, cert: v => v, staff: v => v };
function chips() {
  const out = [];
  for (const g of ['box', 'city', 'cert', 'staff']) for (const v of state[g]) out.push([g, v, LABEL[g](v)]);
  if (state.order) out.push(['order', '', `Up to ${fmt(state.order)} pieces`]);
  if (state.rating) out.push(['rating', '', `${state.rating}+ rating`]);
  if (state.q.trim()) out.push(['q', '', `“${state.q.trim()}”`]);
  $('chips').innerHTML = out.map(([g, v, label]) => `<button type="button" class="chip" data-unset="${g}" data-v="${esc(v)}">${esc(label)} <span aria-hidden="true">×</span></button>`).join('');
}

function card(m) {
  const mo = minOrder(m), boxes = Object.keys(m.types || {}).map(k => BOX_LABEL[k]).filter(Boolean);
  const certs = (m.certs || []).filter(stated);
  const place = [m.city, m.area].filter(Boolean).join(' · ');
  return `<li class="card">
    <h2>${m.website ? `<a href="${esc(m.website)}" target="_blank" rel="noopener">${esc(m.name)}</a>` : esc(m.name)}</h2>
    <p class="place">${esc(place)}</p>
    <dl class="facts">
      <div><dt>Minimum order</dt><dd>${mo ? `${fmt(mo.v)} pieces${mo.stated ? '' : ' <i>(estimated)</i>'}` : 'Not stated'}</dd></div>
      ${m.details?.staff ? `<div><dt>Team</dt><dd>${esc(m.details.staff)}</dd></div>` : ''}
      ${m.rating ? `<div><dt>Rating</dt><dd>★ ${esc(m.rating)}${m.reviews ? ` <i>${fmt(m.reviews)} reviews</i>` : ''}</dd></div>` : ''}
    </dl>
    ${boxes.length ? `<p class="makes">${boxes.slice(0, 4).map(b => `<span>${esc(b)}</span>`).join('')}</p>` : ''}
    ${certs.length ? `<p class="certs">Certified: ${esc(certs.slice(0, 3).join(' · '))}</p>` : ''}
    <div class="acts">
      <a class="btn" href="/suppliers/?maker=${slug(m)}" target="_blank" rel="noopener">Profile</a>
      ${m.whatsapp ? `<a class="btn primary" href="https://wa.me/${esc(m.whatsapp)}" target="_blank" rel="noopener">WhatsApp</a>` : ''}
    </div>
  </li>`;
}

function render() {
  const rows = sorted(all.filter(matches));
  const where = state.city.size ? [...state.city].join(', ') : 'Bengaluru, Mumbai and Delhi NCR';
  $('count').textContent = rows.length
    ? `${fmt(rows.length)} manufacturer${rows.length === 1 ? '' : 's'} in ${where}`
    : 'No manufacturer matches these filters';
  chips();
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
    all = (await (await fetch('/suppliers/makers-all.json')).json()).makers;
  } catch {
    $('failed').hidden = false; $('count').textContent = '';
    return;
  }
  buildRail(); render();
  $('rail').addEventListener('change', changed);
  $('rail').addEventListener('input', e => { if (e.target.id === 'q') { state.q = e.target.value; shown = PAGE; render(); } });
  $('rail').addEventListener('click', e => { if (e.target.id === 'clear') { Object.assign(state, { box: new Set(), city: new Set(), cert: new Set(), staff: new Set(), order: '', rating: '', q: '' }); buildRail(); shown = PAGE; render(); } });
  $('chips').addEventListener('click', e => {
    const b = e.target.closest('[data-unset]'); if (!b) return;
    const g = b.dataset.unset;
    if (g === 'order' || g === 'rating') state[g] = ''; else if (g === 'q') state.q = ''; else state[g].delete(b.dataset.v);
    buildRail(); shown = PAGE; render();
  });
  $('sort').addEventListener('change', e => { state.sort = e.target.value; render(); });
  $('more').addEventListener('click', () => { shown += PAGE; render(); });
}
start();
