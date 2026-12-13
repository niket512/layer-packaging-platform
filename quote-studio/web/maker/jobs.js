// "Quote a job" outputs and saved jobs (agent J). Backend: backend/maker_jobs.py via maker_api.py's jobs block.
//
// renderOutputs(host, ctx, { form, result, adjustPct, jobId?, name?, phone?, leadText?, onSaved?, onField? })
//   The quote text preview, the customer's name and WhatsApp number, and the Send on WhatsApp / Copy / PDF / Share link / Save buttons.
//   onField({name?, phone?}) is called as either is typed, so the caller can keep them across re-renders. Share and PDF save the job
//   first when it has no id yet. Returns { jobId() } so the caller can keep the saved id across re-renders.
// renderJobs(host, ctx, { onOpen })
//   "My jobs": latest first; tapping a row fetches the full job and calls onOpen(job) (job.form refills the form,
//   job.result is the saved snapshot, job.adjust_pct the this-quote-only change). Returns { refresh() }.
// ctx: { makerId (or id), req(method, url, body), toast(msg), el?, inr? }.
import { el as elDefault, inr as inrDefault, ago } from '../shared/util.js';

const CHANGED = 'maker-jobs-changed';
const base = ctx => `/api/makers/${encodeURIComponent(ctx.makerId || ctx.id)}`;

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch { /* fall back */ }
  const ta = document.createElement('textarea');
  ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
  document.body.append(ta); ta.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch { ok = false; }
  ta.remove();
  return ok;
}

export function renderOutputs(host, ctx, { form, result, adjustPct = 0, jobId = null, name = '', phone = '', leadText = '', onSaved, onField } = {}) {
  const el = ctx.el || elDefault;
  let id = jobId, text = '', busy = false;
  const priced = !!(result && result.can_make && (result.breaks || []).length);
  const pre = el('pre', { class: 'mj-text', 'aria-live': 'polite' }, priced ? 'Writing the quote…' : 'The quote text appears when the job is priced.');
  const nameIn = el('input', { class: 'mj-name', type: 'text', maxlength: 80, value: name || '', placeholder: 'Customer or job name', 'aria-label': 'Customer or job name',
    oninput: () => onField && onField({ name: nameIn.value }) });
  const phoneIn = el('input', { class: 'mj-phone', type: 'tel', inputmode: 'tel', maxlength: 20, value: phone || '', placeholder: 'Customer WhatsApp number', 'aria-label': 'Customer WhatsApp number',
    oninput: () => onField && onField({ phone: phoneIn.value }) });
  const linkRow = el('div', { class: 'mj-link', hidden: true });
  const b = (label, cls, fn) => el('button', { class: `btn ${cls}`, type: 'button', disabled: !priced, onclick: fn }, label);

  async function save() {
    const body = { name: nameIn.value.trim() || undefined, form, result, adjust_pct: adjustPct, lead_text: leadText || undefined, customer_phone: phoneIn.value.trim() };
    const job = id ? await ctx.req('PATCH', `${base(ctx)}/jobs/${id}`, body) : await ctx.req('POST', `${base(ctx)}/jobs`, body);
    id = job.id;
    if (!nameIn.value.trim()) nameIn.value = job.name;
    document.dispatchEvent(new CustomEvent(CHANGED));
    onSaved && onSaved(job);
    return job;
  }
  async function shareUrl() {
    if (!id) await save();
    const r = await ctx.req('POST', `${base(ctx)}/jobs/${id}/share`);
    return location.origin + r.url;
  }
  const guard = fn => async () => {
    if (busy) return;
    busy = true;
    try { await fn(); } catch (e) { ctx.toast(e.message || 'Something went wrong'); } finally { busy = false; }
  };

  // the number the way wa.me wants it: digits with the country code (a 10-digit number is Indian); blank opens WhatsApp's own contact picker
  const waNumber = () => {
    let d = phoneIn.value.replace(/\D/g, '');
    if (d.length === 11 && d[0] === '0') d = d.slice(1);
    if (d && (d.length < 10 || d.length > 13)) return null;
    return d.length === 10 ? '91' + d : d;
  };
  const sendWaBtn = b('Send on WhatsApp', 'mj-sendwa', () => {
    const n = waNumber();
    if (n === null) { ctx.toast('The WhatsApp number must have 10 to 13 digits'); return; }
    if (!text) { ctx.toast('The quote text is still being written'); return; }
    window.open(`https://wa.me/${n}?text=${encodeURIComponent(text)}`, '_blank', 'noopener');     // opened inside the tap; nothing is sent from our server
  });
  const copyBtn = b('Copy', 'line mj-copy', guard(async () => {
    ctx.toast(await copyText(text) ? 'Quote copied. Paste it in WhatsApp.' : 'Could not copy. Select the text and copy it.');
  }));
  const pdfBtn = b('PDF', 'line', async () => {
    if (busy) return;
    const w = window.open('about:blank', '_blank');        // opened inside the tap, so it is not blocked
    busy = true;
    try {
      const url = await shareUrl();
      if (w) w.location.href = url + '?print=1'; else location.href = url + '?print=1';
    } catch (e) { if (w) w.close(); ctx.toast(e.message || 'Could not make the PDF'); } finally { busy = false; }
  });
  const shareBtn = b('Share link', 'line', guard(async () => {
    const url = await shareUrl();
    const ok = await copyText(url);
    linkRow.hidden = false;
    linkRow.replaceChildren(el('a', { href: url, target: '_blank', rel: 'noopener' }, url.replace(/^https?:\/\//, '')),
      el('span', { class: 'muted small' }, ' · works for 30 days · deleting the job turns it off'));
    ctx.toast(ok ? 'Link copied. Anyone with it sees the quote, never your rates.' : 'Link ready below.');
  }));
  const saveBtn = b(id ? 'Save changes' : 'Save', 'line', guard(async () => {
    const job = await save();
    saveBtn.textContent = 'Save changes';
    ctx.toast(`Saved to My jobs: ${job.name}`);
  }));

  const sendBtn = el('button', { class: 'mj-send', type: 'button', disabled: !priced, onclick: guard(async () => {
    if (!confirm('Send this lead to Snaplogo? We find another factory for the customer. Only the box details and the lead message go; your price and rates stay with you.')) return;
    if (!id) await save();
    const r = await ctx.req('POST', `${base(ctx)}/jobs/${id}/to-snaplogo`);
    sendBtn.textContent = 'Sent to Snaplogo';
    sendBtn.disabled = true;
    ctx.toast(r.already ? 'Already with Snaplogo' : 'Sent. Snaplogo will take it from here.');
  }) }, "Can't take this job? Send it to Snaplogo");

  host.replaceChildren(el('div', { class: 'mj-out' },
    pre,
    el('div', { class: 'mj-cust' }, nameIn, phoneIn),
    el('div', { class: 'mj-acts' }, sendWaBtn, copyBtn, pdfBtn, shareBtn, saveBtn),
    linkRow,
    sendBtn,
    adjustPct ? el('p', { class: 'mj-adj muted small' }, `Prices include your ${adjustPct > 0 ? '+' : ''}${adjustPct}% for this quote only. Your rates are unchanged.`) : null));

  if (priced) {
    ctx.req('POST', `${base(ctx)}/quote-text`, { form, result, adjust_pct: adjustPct })
      .then(r => { text = r.text; pre.textContent = r.text; })
      .catch(e => { pre.textContent = e.message || 'Could not write the quote text'; copyBtn.disabled = true; });
  }
  return { jobId: () => id };
}

export function renderJobs(host, ctx, { onOpen } = {}) {
  const el = ctx.el || elDefault;
  const inr = ctx.inr || inrDefault;
  const list = el('div', { class: 'mj-list' }, el('p', { class: 'muted small' }, 'Loading your jobs…'));
  host.replaceChildren(el('div', { class: 'mj-jobs' }, list));

  async function open(j) {
    try { onOpen && onOpen(await ctx.req('GET', `${base(ctx)}/jobs/${j.id}`)); } catch (e) { ctx.toast(e.message); }
  }
  async function del(j, ev) {
    ev.stopPropagation();
    if (!confirm(`Delete "${j.name}"? Its share link stops working.`)) return;
    try { await ctx.req('DELETE', `${base(ctx)}/jobs/${j.id}`); ctx.toast('Job deleted'); refresh(); } catch (e) { ctx.toast(e.message); }
  }
  async function refresh() {
    let jobs;
    try { jobs = (await ctx.req('GET', `${base(ctx)}/jobs`)).jobs || []; } catch (e) {
      list.replaceChildren(el('p', { class: 'muted small' }, e.message || 'Could not load your jobs'));
      return;
    }
    if (!jobs.length) {
      list.replaceChildren(el('p', { class: 'mj-empty muted small' }, 'No saved jobs yet. Price a job and tap Save; it shows up here as a template for the next one.'));
      return;
    }
    list.replaceChildren(...jobs.map(j => el('div', { class: 'mj-row', role: 'button', tabindex: 0, onclick: () => open(j),
      onkeydown: e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(j); } } },
      el('div', { class: 'mj-main' },
        el('b', {}, j.name),
        el('span', { class: 'muted small' }, j.summary || '')),
      el('div', { class: 'mj-num' },
        el('b', {}, j.price_per_box != null ? `${inr(j.price_per_box, 2)}/box` : '–'),
        el('span', { class: 'muted small' }, [j.qty ? `${Number(j.qty).toLocaleString('en-IN')} pcs` : '', ago(j.created)].filter(Boolean).join(' · '))),
      el('button', { class: 'mj-del', type: 'button', 'aria-label': `Delete ${j.name}`, title: 'Delete', onclick: e => del(j, e) }, '×'))));
  }
  const onChange = () => { if (!host.isConnected) document.removeEventListener(CHANGED, onChange); else refresh(); };
  document.addEventListener(CHANGED, onChange);
  refresh();
  return { refresh };
}
