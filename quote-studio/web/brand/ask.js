// The chat, simplified (decided after a research + debate round): ONE bar at the foot of every step and ONE answer
// line under it that the next answer replaces. No header, hints, tiles, panel or thread.
//   Applied  → "✓ 5-ply · +₹2.10 · Undo" (the per-box price change; the steps, 3D and price update; the 3D thumbnail and
//              the changed rows flash; the step may change)
// The bar (founder, 6 Dec): no label (the placeholder is the hint), ✦ at its start, a tall textarea (sizes in brand.css)
// with a 2 px purple border and a glow, one pulse on the first visit. It shows only on the steps where typing picks the box:
// L1 Made of (box path) and P Your box (product path) only; hidden from step 2 on and on Review (founder, 6 Dec, round 2).
// The dock and its answer line hide together and come back with the last answer when the brand returns to step 1.
//   Closest  → up to 3 options, each with its price effect; a tap applies it
//   Not made → "Sent to <factory> as a note" (also listed on Review)
//   Photo    → what we read from it (backend/vision.py): "200 ml candle jars · 4 per box · from your photo · Undo ·
//              Change", "Mailer box · full colour, matte · like your photo", "Which one is this box for?" [chips];
//              "Looking at your photo…" while the AI looks (up to 15 s). Nothing blocks; Change opens the chips.
//              A box with no product: "What goes in it?" [product chips · Something else]; two box families read
//              alike: "Which is closest?" with two of our 3D cards and a 2-3 word reason. A tap reuses the reading.
// The answer clears as soon as the brand changes something through the tiles. "/" focuses the bar.
// Backend: POST /api/briefs/<id>/ask (rules first, the AI only when unsure; it never prices), POST /api/asks/<id>/undo.
import { track } from './track.js';
import { readImage, readVideo, unitFromText, setUnitPref } from '../shared/util.js';
import { drawBox } from '../shared/boxart.js';

const PLACEHOLDER = {   // founder (6 Dec): "I need …" framing, in the brand's own words
  L1: 'For example: 1,000 mailer boxes for candles, 8 × 6 × 4 in, logo on the lid',
  P: 'I need it stronger, or 2,000 boxes, or my logo in one colour…',
};
// the steps that show the chat (founder, 6 Dec round 2: step 1 of the box path, "Your box" on the product path)
const CHAT_LEVELS = new Set(['L1', 'P']);
// once a typed or photo request has gone through, the bar goes for the rest of the session (founder, Dec): what the
// brand asked shows pinned on top (brand.js renderAskRec) and they fill the rest in the steps
export const ASKED_KEY = 'snaplogo.asked';
// "Risal Paper doesn't make rigid boxes.": what this factory can't do, as one amber pill so it isn't missed among the
// green "done" pills and the suggestions (8 Dec). The "doesn't …" words are bold. Also used by brand.js on the steps.
const NO_WORDS = /(\b(?:doesn't|does not|don't|only) (?:make|do|print|stock|cut|fit|offer|show|list)s?\b|\bprints up to\b|\bNo [a-z -]+ here\b|\bNot made here\b|\bNot available here\b)/i;
export function notMadePill(el, text) {
  const parts = String(text || '').split(NO_WORDS);
  return el('span', { class: 'ak-no', role: 'note' }, el('span', { class: 'ak-i no', 'aria-hidden': 'true' }, '⊘'),
    el('span', { class: 'ak-txt no' }, ...parts.map((x, i) => i % 2 ? el('b', {}, x) : x)));
}
export const askedRecord = () => { try { return JSON.parse(sessionStorage.getItem(ASKED_KEY) || 'null'); } catch { return null; } };
const chatOn = (lvl, ctx) => CHAT_LEVELS.has(lvl) && askedRecord()?.brief !== ctx?.brief?.id;   // per box: a new box asks again
// a small JPEG of a photo for the pinned request (session storage stays small)
const thumbOf = src => new Promise(ok => {
  const im = new Image();
  im.onload = () => {
    const k = Math.min(1, 160 / Math.max(im.width, im.height)), c = document.createElement('canvas');
    c.width = Math.round(im.width * k); c.height = Math.round(im.height * k);
    c.getContext('2d').drawImage(im, 0, 0, c.width, c.height);
    try { ok(c.toDataURL('image/jpeg', 0.7)); } catch { ok(null); }
  };
  im.onerror = () => ok(null);
  im.src = src;
});
// per-box price before → after an ask (the brief's estimate), for "✓ 5-ply · +₹2.10 · Undo"
const boxPrice = b => { const e = b?.estimate; return e?.ready && e.can_make && e.landed_min != null ? e.landed_min : null; };
const priceDiff = (a, b) => { const x = boxPrice(a), y = boxPrice(b); return x == null || y == null ? null : y - x; };
// Founder note (6 Dec): the chat must stay easy to find. Until the brand has used it once, 2-3 tappable examples
// sit under the bar (one line, sideways scroll on a phone); a photo example opens the camera.
const TIPS = {
  L1: [['Candles in glass jars'], ['T-shirts, 2 per box'], ['📷 Photo of my product', 'photo']],
  P: [['4 per box'], ['Make it stronger'], ['📷 Photo of my product', 'photo']],
};
const USED = 'snaplogo.chat.used';
const used = () => { try { return localStorage.getItem(USED) === '1'; } catch { return false; } };
const markUsed = () => { try { localStorage.setItem(USED, '1'); } catch { /* private mode */ } };
const phone = () => matchMedia('(max-width: 767px)').matches;
const hovers = () => matchMedia('(hover: hover) and (pointer: fine)').matches;
const ICON = {
  camera: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h3l1.6-2.2h6.8L17 8h3v11H4z"/><circle cx="12" cy="13.2" r="3.4"/></svg>',
  send: '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5 12l7-7 7 7"/></svg>',
  check: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.2 4.2L19 7"/></svg>',
  note: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4h10l4 4v12H5z"/><path d="M14 4v5h5M8.5 13h7M8.5 16.5h5"/></svg>',
};
const boxes = new WeakMap();          // ctx -> the live bar, so ctx.focusAsk / "/" can focus it
let lastAnswer = null;                // the latest answer, kept when the step changes (it may have caused the change)
let ownSet = false;                   // true while the bar itself applies something (so it doesn't clear its answer)

async function refresh(ctx, brief, why, how) {
  if (typeof ctx.refresh === 'function') return ctx.refresh(brief, why, how);
  return ctx.set({}, null);
}

// clear the answer when the brand changes something through the tiles
document.addEventListener('snaplogo:set', () => {
  if (ownSet) return;
  lastAnswer = null;
  document.querySelectorAll('.ak-answer').forEach(n => { n.replaceChildren(); n.classList.remove('on'); });
});
// "/" anywhere (outside a field) puts the cursor in the bar
document.addEventListener('keydown', e => {
  if (e.key !== '/' || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.target.closest?.('input, textarea, select, [contenteditable="true"]')) return;
  const i = document.querySelector('.ak-input');
  if (i && i.offsetParent) { e.preventDefault(); i.focus(); }    // not while the chat is hidden (Look & order on)
});

let current = null;                    // the mounted bar (one per page)
export function pickPhoto() { current?.pickPhoto(); }
export function setAskLevel(level) { current?.setLevel(level); }

/** The bar. Returns {focus(level, focus, label), el}. */
export function askBox(host, ctx, level, focus) {
  const { el, inr } = ctx;
  const state = { level, focus: focus || null, images: [], busy: false };
  // a tall multi-line box (founder, 6 Dec): Enter sends, Shift+Enter adds a line
  const input = el('textarea', { class: 'ak-input', maxlength: 500, autocomplete: 'off', enterkeyhint: 'send', rows: 3,
    placeholder: PLACEHOLDER[level] || PLACEHOLDER.P, 'aria-label': 'Type what you need, or what you can\'t find' });
  input.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); input.form?.requestSubmit(); }
  });
  // no `capture`: phones offer camera, photo library or files; desktops open the file picker
  // artwork too (QA 21): SVG is drawn to a picture; PDF and AI files go to the factory with the box (Spec page)
  const file = el('input', { type: 'file', accept: 'image/png,image/jpeg,image/webp,image/svg+xml,.svg,video/*,.mp4,.mov,.webm,application/pdf,.pdf,.ai,application/postscript,application/illustrator', hidden: true });
  const thumbs = el('div', { class: 'ak-thumbs' });
  const sendBtn = el('button', { type: 'submit', class: 'ak-send', 'aria-label': 'Send', html: ICON.send });
  const camBtn = el('button', { type: 'button', class: 'ak-cam', 'aria-label': 'Add a design, or a photo or video of your product or a box you like',
    title: 'Add a design, or a photo or video of your product or a box you like', onclick: () => file.click() },
    el('span', { class: 'ak-cami', html: ICON.camera }), el('span', { class: 'ak-camt' }, 'Add design/photo', el('span', { class: 'ak-camv' }, '/video')));   // labelled, not a bare icon (founder, Dec)
  const spark = el('span', { class: 'ak-spark', 'aria-hidden': 'true' }, '✦');
  const form = el('form', { class: 'ak-form', autocomplete: 'off' }, spark, thumbs, input, camBtn, sendBtn, file);
  // the box looks like one text field: a tap on its blank part (below the text, around the buttons) types, not nothing
  form.addEventListener('click', e => { if (e.target === form || e.target === spark || e.target === thumbs) input.focus(); });
  const answer = el('div', { class: 'ak-answer', role: 'status', 'aria-live': 'polite' });
  const tips = el('div', { class: 'ak-tips' });
  // while a step's own field has the keyboard (phone), the bar folds to this pill: still there, one tap away
  // (unfold first: the input is display:none while body.kb-step is on, and focus() on a hidden field does nothing)
  const pill = el('button', { type: 'button', class: 'ak-pill', onclick: () => { document.body.classList.remove('kb-step'); input.focus(); } },
    el('span', { class: 'ak-pill-i', html: ICON.camera }), 'Ask or change anything…');
  const root = el('div', { class: 'ak' }, form, tips, answer, pill);
  host.append(root);
  const lvl = document.getElementById('level');
  let at = null;                        // phone: the scroll position when the answer showed (see the scroll listener below)
  // shown on L1 / P only; the answer line lives inside the dock, so it hides and comes back with it
  const place = lvl => {
    const on = chatOn(lvl, ctx);
    host.classList.toggle('off', !on);
    host.hidden = !on;
    document.body.classList.toggle('chat-off', !on);
    if (!on && root.contains(document.activeElement)) document.activeElement.blur();
    if (on && answer?.classList.contains('on')) at = lvl?.scrollTop ?? 0;   // back on step 1: the answer stays until the next scroll-on
  };
  place(level);
  const drawTips = () => {
    const show = !used();
    root.classList.toggle('fresh', show);
    root.classList.toggle('fresh-first', show && ['L1', 'P'].includes(state.level));   // the one hint: first step only
    // Founder (6 Dec): no "Try" suggestion chips under the chat. Kept the code path off.
    tips.replaceChildren(...(false ? [el('span', { class: 'ak-try' }, 'Try'), ...(TIPS[state.level] || TIPS.P).map(([t, kind]) => el('button', { type: 'button', class: 'ak-tip',
      onclick: () => {
        if (kind === 'photo') { state.autoSend = true; file.click(); return; }
        if (kind === 'logo') { ctx.pickLogo?.(); return; }
        if (kind === 'note') { input.value = 'Note for the factory: '; input.focus(); return; }
        input.value = t; form.requestSubmit();
      } }, t))] : []));
  };
  drawTips();
  // one gentle pulse of the border, 2 s after the very first load (remembered: never repeats; none with reduced motion)
  try {
    if (!localStorage.getItem('snaplogo.chat.pulsed')) {
      localStorage.setItem('snaplogo.chat.pulsed', '1');
      setTimeout(() => { form.classList.remove('pulse'); void form.offsetWidth; form.classList.add('pulse'); }, 2000);
    }
  } catch { /* private mode: no pulse */ }
  // phone: after an answer, the bar shrinks back to one line once the brand scrolls on (the answer stays until then)
  new MutationObserver(() => { at = answer.classList.contains('on') ? (lvl?.scrollTop ?? 0) : null; })
    .observe(answer, { attributes: true, attributeFilter: ['class'], childList: true });
  lvl?.addEventListener('scroll', () => {
    if (!phone() || host.hidden || at == null || state.busy || answer.querySelector('.ak-pick')) return;   // hidden: keep it for the return
    if (Math.abs(lvl.scrollTop - at) > 160) { answer.classList.remove('on'); at = null; }
  }, { passive: true });

  // a photo waiting to go: the box says what happens next, not the typing example (QA, 9 Dec)
  const drawThumbs = () => {
    thumbs.replaceChildren(...state.images.map((im, i) =>
      el('span', { class: 'ak-thumb' + (im.video ? ' vid' : '') }, el('img', { src: im.data_url, alt: '' }),
        im.video ? el('span', { class: 'ak-vid', 'aria-hidden': 'true' }, '▶') : null,
        el('button', { type: 'button', 'aria-label': 'Remove photo', onclick: () => { state.images.splice(i, 1); drawThumbs(); } }, '×'))));
    const what = state.images.every(im => im.video) ? 'Video' : 'Photo';
    input.placeholder = state.images.length
      ? `${state.images.length > 1 ? what + 's' : what} added. Add the quantity or size if you know them, or just send ↑`
      : PLACEHOLDER[state.level] || PLACEHOLDER.P;
    root.classList.toggle('has-pic', state.images.length > 0);
  };
  file.addEventListener('change', async () => {
    const docs = [...file.files].filter(f => /\.(pdf|ai)$/i.test(f.name) || /pdf|postscript|illustrator/.test(f.type));
    for (const f of docs) {
      try {
        if (f.size > 15 * 1024 * 1024) throw new Error(`${f.name} is larger than 15 MB`);
        const data_url = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = () => no(new Error('Could not read the file')); r.readAsDataURL(f); });
        await ctx.api(`/api/briefs/${ctx.brief.id}/files`, { method: 'POST', body: { name: f.name, data_url } });
        ctx.toast(`${f.name} attached. ${ctx.market ? 'The manufacturers you ask get' : `${ctx.brief.maker?.name || 'The factory'} gets`} it with your box.`);
        track('photo_upload', { level: state.level, kb: Math.round(f.size / 1024), file: true });
      } catch (e) { ctx.toast(e.message); }
    }
    for (const f of [...file.files].filter(f => !docs.includes(f)).slice(0, 2 - state.images.length)) {
      try {
        const vid = /^video\//.test(f.type) || /\.(mp4|mov|m4v|webm|3gp)$/i.test(f.name);
        if (vid) ctx.toast('Reading your video…');
        const im = vid ? await readVideo(f, 1280) : await readImage(f, 1280);
        state.images.push(im);
        track('photo_upload', { level: state.level, kb: Math.round((im.data_url?.length || 0) * 0.75 / 1024), auto_send: !!state.autoSend,
          ...(vid ? { video: true, secs: im.video.secs, video_mb: Math.round(f.size / 1048576) } : {}) });
      } catch (e) { ctx.toast(e.message); track('photo_upload', { level: state.level, ok: false, why: 'read_failed', video: /^video\//.test(f.type) || undefined }); }
    }
    file.value = '';
    drawThumbs();
    input.focus();
    if (state.autoSend && state.images.length) { state.autoSend = false; form.requestSubmit(); }
  });

  const price = d => d == null || Math.abs(d) < 0.005 ? null
    : el('span', { class: 'ak-delta' + (d < 0 ? ' down' : '') }, `${d > 0 ? '+' : '−'}${inr(Math.abs(d), 2)}`);
  // "✓ 5-ply · +₹2.10 · Undo": the price change, set off by a dot, in the confirmation line
  const effect = d => { const p = price(d); return p ? [el('span', { class: 'ak-sep', 'aria-hidden': 'true' }, '·'), p, el('span', { class: 'ak-sep', 'aria-hidden': 'true' }, '·')] : []; };

  const undoBtn = r => el('button', { type: 'button', class: 'ak-undo', onclick: async () => {
    try {
      const u = await ctx.api(`/api/asks/${r.ask_id}/undo`, { method: 'POST', body: {} });
      r.undone = true;
      track('ask_undo', { ask_id: r.ask_id, photo: !!r.photo });
      ownSet = true;
      await refresh(ctx, u.brief, 'undone', 'undo');   // the restored rows say why they changed back
      ownSet = false;
      answer.replaceChildren(el('span', { class: 'ak-txt muted' }, 'Undone.'));
    } catch (e) { ownSet = false; ctx.toast(e.message); }
  } }, 'Undo');

  // a photo's answer (backend/vision.py): what we read, Undo and Change; or which product; or why we couldn't;
  // then, under a lead ("What goes in it?", "Which is closest?"), the taps that settle the rest (no new AI call)
  function showPhoto(r) {
    const p = r.photo, kids = [];
    const applied = r.applied && Object.keys(r.applied).length;
    const pickOne = p.choices?.length && !p.lead;          // "Which one is this box for?"
    if (pickOne) {
      kids.push(el('span', { class: 'ak-txt lead' }, p.line));
      for (const c of p.choices) kids.push(el('button', { type: 'button', class: 'ak-opt',
        onclick: () => { track('ask_suggestion_tap', { ask_id: r.ask_id, kind: 'photo_pick' }); send({ photo: { ask: r.ask_id, pick: c.pick } }, 'One moment…'); } }, c.label));
    } else if (applied) {
      kids.push(el('span', { class: 'ak-i ok', html: ICON.check }), el('span', { class: 'ak-txt' }, p.line), ...effect(r.delta));
      if (!r.undone) kids.push(undoBtn(r));
      if (!r.undone && p.change && !p.lead) kids.push(el('button', { type: 'button', class: 'ak-undo',
        onclick: () => ctx.go(p.change.level, p.change.focus) }, 'Change'));
    } else if (p.line !== p.lead) {
      kids.push(el('span', { class: 'ak-txt' + (p.fail ? ' no' : '') }, p.line));
    }
    if (p.not_made) kids.push(noLine(p.not_made));
    if (p.lead && p.choices?.length && !r.undone) {
      const row = el('div', { class: 'ak-pick' }, el('span', { class: 'ak-txt lead' }, p.lead));
      const cards = p.choices.filter(c => c.design);
      if (cards.length) {                                   // "Which is closest?": our 3D cards, a tap pins the box
        row.append(el('div', { class: 'ak-cards' }, ...cards.map(c => el('button', { type: 'button', class: 'ak-card',
          'aria-label': `${c.label}: ${c.why}`,
          onmouseenter: hovers() ? () => safe(() => ctx.preview({ design: c.design })) : null, onmouseleave: hovers() ? () => safe(() => ctx.endPreview()) : null,
          onclick: () => send({ photo: { ask: r.ask_id, design: c.design } }, 'One moment…') },
          el('span', { class: 'art' }, drawBox(c.art, c.art_dims || [3, 2, 1.2], { title: c.label })),
          el('b', {}, c.label), c.why ? el('span', { class: 'why' }, c.why) : null))));
      } else {                                              // "What goes in it?": product chips, then Something else
        for (const c of p.choices) row.append(el('button', { type: 'button', class: 'ak-opt' + (c.other ? ' other' : ''),
          onclick: () => c.other ? somethingElse()
            : send({ photo: { ask: r.ask_id, ...(c.usecase ? { usecase: c.usecase } : { pick: c.pick }) } }, 'One moment…') },
          c.label));
      }
      kids.push(row);
    }
    if (p.tail && !r.undone) kids.push(el('span', { class: 'ak-txt ask-more' }, p.tail));
    answer.replaceChildren(...kids);
    answer.classList.add('on');
    answer.classList.toggle('ok', !!applied && !pickOne && !p.lead);
  }

  // "Risal Paper doesn't make rigid boxes.": what this factory can't do, as one amber pill so it isn't missed
  // among the green "done" pills and the suggestions (8 Dec). The "doesn't …" words are bold.
  const noLine = text => notMadePill(el, text);

  // one answer line (replaces the previous one)
  function show(r) {
    if (!r) { answer.replaceChildren(); answer.classList.remove('on', 'ok'); return; }
    answer.classList.remove('ok');
    if (r.photo) return showPhoto(r);
    const applied = r.applied && Object.keys(r.applied).length;
    const kids = [];
    if (applied) {
      const ls = r.labels || [];
      const what = ls.length ? ls.filter(l => !ls.some(o => o !== l && o.includes(l))).join(', ') : 'Done';
      kids.push(el('span', { class: 'ak-i ok', html: ICON.check }), el('span', { class: 'ak-txt' }, what), ...effect(r.delta));
      if (!r.undone) kids.push(undoBtn(r));
    } else if (r.suggestions?.length) {
      if (r.unmet?.length && !r.noted) {                  // "Rigid boxes coming soon." first, then the closest we make
        kids.push(noLine(r.not_made || r.reply));
        r = { ...r, unmet: [] };
      }
      kids.push(el('span', { class: 'ak-txt lead' }, r.suggest_label === 'Ways to save' ? 'Ways to save:' : 'Closest we have:'));
      for (const sg of r.suggestions.slice(0, 3)) {
        const d = sg.saving != null ? -sg.saving : sg.delta;
        kids.push(el('button', { type: 'button', class: 'ak-opt',
          onmouseenter: hovers() ? () => safe(() => ctx.preview(sg.set)) : null, onmouseleave: hovers() ? () => safe(() => ctx.endPreview()) : null,
          onclick: async () => {
            ownSet = true;
            track('ask_suggestion_tap', { ask_id: r.ask_id, kind: r.suggest_label === 'Ways to save' ? 'save' : 'closest', keys: Object.keys(sg.set || {}) });
            try {
              const before = ctx.brief;
              await ctx.set(sg.set, sg.label, { source: 'chat' });
              show({ ...r, suggestions: [], applied: sg.set, labels: [sg.label.replace(/ · saves.*$/, '')], undone: true, delta: priceDiff(before, ctx.brief) });
              (ctx.afterChat || ctx.flash)?.(Object.keys(sg.set));
            } finally { ownSet = false; }
          } }, sg.label.replace(/ · saves.*$/, ''), d == null && sg.price != null ? el('span', { class: 'ak-delta' }, inr(sg.price, 2)) : price(d)));
      }
    }
    if (r.unmet?.length && r.noted) {                    // on Review a note is what the brand asked for
      kids.push(el('span', { class: 'ak-i note', html: ICON.note }),
        el('span', { class: 'ak-txt note' }, `Added as a note for ${ctx.market ? 'the manufacturers' : r.factory || 'the factory'}`));
    } else if (r.unmet?.length) {                         // we don't have it: say so, change nothing
      kids.push(noLine(applied ? (r.not_made_short || 'Not available here') : (r.not_made || r.reply)));
    }
    if (!kids.length) kids.push(el('span', { class: 'ak-txt' }, r.reply || 'Noted.'));
    if (r.logo_pick && ctx.pickLogo) kids.push(el('button', { type: 'button', class: 'ak-undo', onclick: () => ctx.pickLogo() }, 'Upload logo'));
    if (applied && r.alternatives?.length) kids.push(el('button', { type: 'button', class: 'ak-undo', onclick: async () => {
      const alt = r.alternatives.shift();
      ownSet = true;
      track('ask_suggestion_tap', { ask_id: r.ask_id, kind: 'another' });
      try { const before = ctx.brief; await ctx.set(alt.set, alt.label, { source: 'chat' }); r.labels = [alt.label]; r.delta = priceDiff(before, ctx.brief); show(r); (ctx.afterChat || ctx.flash)?.(Object.keys(alt.set)); }
      finally { ownSet = false; }
    } }, 'Another'));
    if (r.usecase && !r.undone) kids.push(el('button', { type: 'button', class: 'ak-undo', onclick: () => ctx.leaveProduct?.() }, 'Pick a box type instead'));
    const away = r.usecase ? [] : (ctx.offscreenChanges?.() || []);
    for (const a of away.slice(0, 2)) kids.push(el('button', { type: 'button', class: 'ak-next', onclick: () => ctx.go(a.level) }, `↓ ${a.label}`));
    answer.replaceChildren(...kids);
    answer.classList.add('on');
    answer.classList.toggle('ok', !!applied && !r.unmet?.length);   // "✓ 5-ply · Undo" as a green pill
  }

  // "Something else": the bar asks what goes in it (their words; the box from the photo stays pinned)
  function somethingElse() {
    input.placeholder = 'What goes in it? e.g. candles in jars';
    if (ctx.focusAsk) ctx.focusAsk(null, true); else input.focus();
  }

  form.addEventListener('submit', e => {
    e.preventDefault();
    const text = input.value.trim();
    if (state.busy) return;
    if (!text && !state.images.length) { input.focus(); return; }   // an empty send: the cursor goes back to the box
    const u = unitFromText(text);
    if (u) setUnitPref(u);                            // sizes read back in the unit they typed (QA 20)
    track('ask_sent', { level: state.level, chars: text.length, photos: state.images.length });   // never the text itself
    send({ text, images: state.images },
      state.images.length ? 'Looking at your photo…' : state.level === 'L1' ? 'Picking for you…' : 'One moment…');
  });

  async function send(extra, busyText) {
    if (state.busy) return;
    state.busy = true;
    if (!used()) { markUsed(); drawTips(); }
    root.classList.add('busy');
    input.readOnly = true;
    // a clear working state (founder, Dec): a spinner and a line that moves on while we wait
    const steps = [busyText, extra.images?.length || extra.photo ? 'Matching boxes…' : 'Finding your box…', 'Working out the price…'];
    const line = el('span', { class: 'ak-txt' }, steps[0]);
    answer.replaceChildren(el('span', { class: 'ak-proc', role: 'status' }, el('i', { class: 'ak-spin', 'aria-hidden': 'true' }), line));
    answer.classList.add('on');
    let si = 0;
    const tick = setInterval(() => { if (si < steps.length - 1) line.textContent = steps[++si]; }, 1400);
    try {
      const r = await ctx.api(`/api/briefs/${ctx.brief.id}/ask`, { method: 'POST',
        body: { level: state.level === 'review' ? 'L4' : state.level, focus: state.focus, ...extra } });
      if (!extra.photo) { input.value = ''; state.images = []; drawThumbs(); }
      const { brief, ...lite } = r;
      if (r.applied && Object.keys(r.applied).length) lite.delta = priceDiff(ctx.brief, brief);
      lastAnswer = { r: lite, brief: ctx.brief.id, at: Date.now() };
      show(lite);
      const applied = r.applied && Object.keys(r.applied).length;
      ownSet = true;
      try {
        if (applied || r.unmet?.length) await refresh(ctx, r.brief, r.photo ? (r.photo.fail ? null : 'from your photo') : 'from your chat');
        const stay = r.photo && !r.go;                     // a look kept for later: no trip to a locked step
        if (ctx.afterChat) ctx.afterChat(applied && !stay ? Object.keys(r.applied) : [], r.go);
        else if (r.go && r.go.level && r.go.level !== state.level) ctx.go(r.go.level, r.go.focus);
        show(lite);                                        // again, so the "Next:" hint reflects the new state
      } finally { ownSet = false; }
      if (r.photo && (r.photo.fail || r.photo.tail)) (ctx.focusAsk ? ctx.focusAsk() : input.focus());   // "What do you ship?" / "What goes in it?"
      // done with the bar: something was set and nothing is waiting on the brand here (a photo we couldn't read,
      // "Which is closest?", "What goes in it?" keep it)
      const waiting = r.photo && (r.photo.fail || r.photo.tail || r.photo.choices?.length || r.photo.lead);
      if (!extra.photo) state.lastSent = { text: extra.text || '', images: extra.images || [] };   // a photo pick answers this one
      if (applied && !waiting) {
        const sent = extra.photo ? (state.lastSent || {}) : extra;
        const imgs = (await Promise.all((sent.images || []).map(im => thumbOf(im.data_url)))).filter(Boolean);
        const ls = r.labels || [];
        const line = r.photo?.line || (ls.length ? ls.filter(l => !ls.some(o => o !== l && o.includes(l))).join(', ') : '');
        const no = r.unmet?.length && !r.noted ? (r.not_made || r.not_made_short || '') : '';   // kept on the steps (8 Dec)
        const rec = { text: sent.text || '', imgs, line, no, brief: ctx.brief.id, at: Date.now() };
        try { sessionStorage.setItem(ASKED_KEY, JSON.stringify(rec)); }
        catch { try { sessionStorage.setItem(ASKED_KEY, JSON.stringify({ ...rec, imgs: [] })); } catch { /* private mode */ } }
        track('ask_done', { photos: imgs.length, chars: rec.text.length });
        place(state.level);
        ctx.onAsked?.(rec);
      }
    } catch (err) {
      show({ reply: err.status === 429 ? 'One moment, then send it again.' : 'Couldn\'t reach us. Try again.' });
    } finally {
      clearInterval(tick);
      state.busy = false;
      root.classList.remove('busy');
      input.readOnly = false;
      answer.classList.remove('fade');
    }
  }

  // a new step re-mounts the bar: keep the answer that brought the brand here (for a minute)
  if (lastAnswer && lastAnswer.brief === ctx.brief?.id && Date.now() - lastAnswer.at < 60000) show(lastAnswer.r);

  const api = {
    el: root,
    pickPhoto() { state.autoSend = true; file.click(); },
    setLevel(lvl) {
      state.level = lvl;
      if (PLACEHOLDER[lvl]) input.placeholder = PLACEHOLDER[lvl];
      place(lvl);
      drawTips();
    },
    focus(lvl, fcs) {
      if (lvl) state.level = lvl;
      state.focus = fcs || null;
      input.focus();
    },
  };
  boxes.set(ctx, api);
  current = api;
  return api;
}

const safe = fn => { try { fn(); } catch { /* the shell may not preview */ } };

/** Kept for callers; the dashed "Describe it" tiles were removed when the chat was simplified. */
export function describeTile() { return null; }
