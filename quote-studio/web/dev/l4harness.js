// Dev harness for L4 (look.js), Review and the ask box without the brand shell.
// /dev/look.html?maker=MK-NANDI&logo=1   (&brief=BR-XXXX to reopen, &focus=finish to pulse a group)
import { el, svg, inr } from '/shared/util.js';
import { createBoxViewer, PRINT_DEFAULT } from '/shared/box3d.js';
import { renderLook, renderReview } from '/brand/look.js';
import { askBox } from '/brand/ask.js';

const P = new URLSearchParams(location.search);
const page = document.body.dataset.page;
async function api(path, { method = 'GET', body } = {}) {
  const r = await fetch(path, { method, headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined });
  const d = await r.json().catch(() => null);
  if (!r.ok) throw new Error((d && d.error) || `Request failed (${r.status})`);
  return d;
}
function toast(msg) { const t = el('div', { class: 'toast' }, msg); document.body.append(t); setTimeout(() => t.remove(), 2600); }

function makeLogo(hex) {
  const c = document.createElement('canvas'); c.width = 360; c.height = 160;
  const g = c.getContext('2d');
  g.fillStyle = hex; g.beginPath(); g.arc(70, 80, 52, 0, Math.PI * 2); g.fill();
  g.fillStyle = '#fff'; g.font = 'bold 54px Georgia'; g.textAlign = 'center'; g.fillText('m', 70, 98);
  g.fillStyle = hex; g.textAlign = 'left'; g.font = '600 64px Georgia'; g.fillText('mitti', 140, 102);
  return c.toDataURL('image/png');
}

async function boot() {
  let id = P.get('brief');
  if (!id) {
    const b = await api('/api/briefs', { method: 'POST', body: { maker: P.get('maker') || 'MK-NANDI' } });
    id = b.id;
    const set = { style: 'mailer', inner_dims: [250, 180, 80], quantity: 1000, print_look: P.get('look') || 'logo' };
    if (P.get('design')) set.design = P.get('design');
    await api(`/api/briefs/${id}/config`, { method: 'POST', body: { set, lite: true } });
    if (P.get('logo')) {
      const hex = P.get('colour') || '#C2410C';
      await api(`/api/briefs/${id}`, { method: 'PATCH', body: { logo: makeLogo(hex) } });
      await api(`/api/briefs/${id}`, { method: 'PATCH', body: { brand_colour: hex } });   // a new logo clears the colour
    }
    if (P.get('ask')) {
      for (const t of P.get('ask').split('|')) await new Promise(r => setTimeout(r, 2100)).then(() => api(`/api/briefs/${id}/ask`, { method: 'POST', body: { level: 'L4', text: t } })).catch(() => {});
    }
    P.set('brief', id); history.replaceState(null, '', '?' + P.toString());
  }
  const host = document.getElementById('level'), askHost = document.getElementById('ask'), stage = document.getElementById('stage'), bar = document.getElementById('bar');
  const viewer = createBoxViewer(stage, { labels: true, toScale: true, autoRotate: false });
  const ctx = {
    brief: await api(`/api/briefs/${id}`), api, toast, inr, el, svg, viewer, focus: P.get('focus'),
    async set(updates, label) {
      const r = await api(`/api/briefs/${id}/config`, { method: 'POST', body: { set: updates, lite: true } });
      ctx.brief = r.brief; if (label) toast(label); draw(); return r.brief;
    },
    async clear(fields) { const r = await api(`/api/briefs/${id}/config`, { method: 'POST', body: { set: {}, clear: fields, lite: true } }); ctx.brief = r.brief; draw(); return r.brief; },
    async refresh(brief) { ctx.brief = brief || await api(`/api/briefs/${id}`); draw(); return ctx.brief; },
    preview(updates) {
      clearTimeout(ctx._pt);
      ctx._pt = setTimeout(async () => {
        try { const r = await api(`/api/briefs/${id}/preview`, { method: 'POST', body: { set: updates } }); paintStage({ ...ctx.brief, ...r }, true); } catch { /* */ }
      }, 120);
    },
    endPreview() { clearTimeout(ctx._pt); paintStage(ctx.brief); },
    go(level, focus) {
      const url = level === 'review' ? `/dev/review.html?brief=${id}` : level === 'L4' ? `/dev/look.html?brief=${id}${focus ? '&focus=' + focus : ''}` : null;
      if (url) location.href = url; else toast(`Shell would open ${level}${focus ? ' · ' + focus : ''}`);
    },
  };
  function paintStage(b, live) {
    const eff = b.effective || {}, g = b.geometry;
    const colour = eff.print_look === 'full' ? (b.brand_colour || PRINT_DEFAULT) : (eff.board_colour === 'white' ? 'white' : 'kraft');
    viewer.set({ style: eff.style || 'mailer', dims: g ? g.outer_mm : [300, 220, 90], labelDims: g ? g.inner_mm : null, colour,
      logo: b.assets?.logo || null, look: eff.print_look || 'none', finish: eff.finish || 'none', features: eff.features || [] });
    const e = b.estimate || {};
    bar.replaceChildren(e.ready && e.can_make
      ? el('div', {}, el('div', { class: 'p' }, inr(e.landed_min, 2), el('span', {}, ' a box · ' + e.qty.toLocaleString('en-IN') + ' · all-in')),
        el('div', { class: 'muted small' }, live ? 'Preview, not saved' : `${b.maker?.name} · ${e.lead_min} days`))
      : el('div', { class: 'muted' }, 'No price yet'),
      el('button', { class: 'btn', onclick: () => ctx.go(page === 'review' ? 'L4' : 'review') }, page === 'review' ? 'Back to look' : 'Review →'));
  }
  function draw() {
    paintStage(ctx.brief);
    (page === 'review' ? renderReview : renderLook)(host, ctx);
  }
  askBox(askHost, ctx, page === 'review' ? 'review' : 'L4', null);
  draw();
  if (P.get('say')) setTimeout(() => {      // type into the ask box, for screenshots
    const i = askHost.querySelector('input[type=text]'); i.value = P.get('say');
    i.form.requestSubmit();
  }, 600);
}
boot().catch(e => { document.body.append(el('pre', { class: 'error-box' }, e.stack || e.message)); });
