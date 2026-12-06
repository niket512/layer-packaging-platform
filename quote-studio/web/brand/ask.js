// The chat, simplified (decided after a research + debate round): ONE bar at the foot of every step and ONE answer
// line under it that the next answer replaces. No header, hints, tiles, panel or thread.
//   Applied  → "✓ Board → 5-ply · Undo" (the steps, 3D and price update; the "Your box" chips flash; the step may change)
//   Closest  → up to 3 options, each with its price effect; a tap applies it
//   Not made → "Sent to <factory> as a note" (also listed on Review)
//   Photo    → what we read from it (backend/vision.py): "200 ml candle jars · 4 per box · from your photo · Undo ·
//              Change", "Mailer box · full colour, matte · like your photo", "Which one is this box for?" [chips];
//              "Looking at your photo…" while the AI looks (up to 15 s). Nothing blocks; Change opens the chips.
// The answer clears as soon as the brand changes something through the tiles. "/" focuses the bar.
// Backend: POST /api/briefs/<id>/ask (rules first, the AI only when unsure; it never prices), POST /api/asks/<id>/undo.
import { track } from './track.js';
import { readImage } from '../shared/util.js';

const PLACEHOLDER = {
  L1: 'e.g. candles in glass jars',
  P: '4 per box, 300 ml jar, exact size…',
  L2: 'Drawer box, pizza box, 2 kg…',
  L3: '20×15×8 cm, 5 ply, stronger…',
  L4: 'Gold foil, ribbon, 2,000 boxes…',
  review: 'A change, or a note for the factory…',
};
const LABEL = { L1: 'What are you packing?' };   // a fixed label in the bar on Box type: the use-case door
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
  if (i) { e.preventDefault(); i.focus(); }
});

let current = null;                    // the mounted bar (one per page)
export function pickPhoto() { current?.pickPhoto(); }
export function setAskLevel(level) { current?.setLevel(level); }

/** The bar. Returns {focus(level, focus, label), el}. */
export function askBox(host, ctx, level, focus) {
  const { el, inr } = ctx;
  const state = { level, focus: focus || null, images: [], busy: false };
  const input = el('input', { type: 'text', class: 'ak-input', maxlength: 500, autocomplete: 'off', enterkeyhint: 'send',
    placeholder: PLACEHOLDER[level] || PLACEHOLDER.L4, 'aria-label': 'Type what you need, or what you can\'t find' });
  const file = el('input', { type: 'file', accept: 'image/png,image/jpeg,image/webp', capture: 'environment', hidden: true });
  const thumbs = el('div', { class: 'ak-thumbs' });
  const sendBtn = el('button', { type: 'submit', class: 'ak-send', 'aria-label': 'Send', html: ICON.send });
  const camBtn = el('button', { type: 'button', class: 'ak-cam', 'aria-label': 'Add a photo of your product or a box you like',
    title: 'Add a photo of your product or a box you like', html: ICON.camera, onclick: () => file.click() });
  const label = el('label', { class: 'ak-label', hidden: !LABEL[level] }, LABEL[level] || '');
  const form = el('form', { class: 'ak-form', autocomplete: 'off' }, thumbs, label, input, camBtn, sendBtn, file);
  const answer = el('div', { class: 'ak-answer', role: 'status', 'aria-live': 'polite' });
  const root = el('div', { class: 'ak' }, form, answer);
  host.append(root);

  const drawThumbs = () => thumbs.replaceChildren(...state.images.map((im, i) =>
    el('span', { class: 'ak-thumb' }, el('img', { src: im.data_url, alt: '' }),
      el('button', { type: 'button', 'aria-label': 'Remove photo', onclick: () => { state.images.splice(i, 1); drawThumbs(); } }, '×'))));
  file.addEventListener('change', async () => {
    for (const f of [...file.files].slice(0, 2 - state.images.length)) {
      try {
        const im = await readImage(f, 1280);
        state.images.push(im);
        track('photo_upload', { level: state.level, kb: Math.round((im.data_url?.length || 0) * 0.75 / 1024), auto_send: !!state.autoSend });
      } catch (e) { ctx.toast(e.message); track('photo_upload', { level: state.level, ok: false, why: 'read_failed' }); }
    }
    file.value = '';
    drawThumbs();
    input.focus();
    if (state.autoSend && state.images.length) { state.autoSend = false; form.requestSubmit(); }
  });

  const price = d => d == null || Math.abs(d) < 0.005 ? null
    : el('span', { class: 'ak-delta' + (d < 0 ? ' down' : '') }, `${d > 0 ? '+' : '−'}${inr(Math.abs(d), 2)}`);

  const undoBtn = r => el('button', { type: 'button', class: 'ak-undo', onclick: async () => {
    try {
      const u = await ctx.api(`/api/asks/${r.ask_id}/undo`, { method: 'POST', body: {} });
      r.undone = true;
      track('ask_undo', { ask_id: r.ask_id, photo: !!r.photo });
      ownSet = true;
      await refresh(ctx, u.brief, undefined, 'undo');
      ownSet = false;
      answer.replaceChildren(el('span', { class: 'ak-txt muted' }, 'Undone.'));
    } catch (e) { ownSet = false; ctx.toast(e.message); }
  } }, 'Undo');

  // a photo's answer (backend/vision.py): what we read, Undo and Change; or which product; or why we couldn't
  function showPhoto(r) {
    const p = r.photo, kids = [];
    const applied = r.applied && Object.keys(r.applied).length;
    if (p.choices?.length) {
      kids.push(el('span', { class: 'ak-txt lead' }, p.line));
      for (const c of p.choices) kids.push(el('button', { type: 'button', class: 'ak-opt',
        onclick: () => { track('ask_suggestion_tap', { ask_id: r.ask_id, kind: 'photo_pick' }); send({ photo: { ask: r.ask_id, pick: c.pick } }, 'One moment…'); } }, c.label));
    } else if (applied) {
      kids.push(el('span', { class: 'ak-i ok', html: ICON.check }), el('span', { class: 'ak-txt' }, p.line));
      if (!r.undone) kids.push(undoBtn(r));
      if (!r.undone && p.change) kids.push(el('button', { type: 'button', class: 'ak-undo',
        onclick: () => ctx.go(p.change.level, p.change.focus) }, 'Change'));
    } else {
      kids.push(el('span', { class: 'ak-txt' + (p.fail ? ' no' : '') }, p.line));
    }
    if (p.not_made) kids.push(el('span', { class: 'ak-i no' }, '–'), el('span', { class: 'ak-txt no' }, p.not_made));
    if (p.tail && !r.undone) kids.push(el('span', { class: 'ak-txt ask-more' }, p.tail));
    answer.replaceChildren(...kids);
    answer.classList.add('on');
  }

  // one answer line (replaces the previous one)
  function show(r) {
    if (!r) { answer.replaceChildren(); answer.classList.remove('on'); return; }
    if (r.photo) return showPhoto(r);
    const applied = r.applied && Object.keys(r.applied).length;
    const kids = [];
    if (applied) {
      const ls = r.labels || [];
      const what = ls.length ? ls.filter(l => !ls.some(o => o !== l && o.includes(l))).join(', ') : 'Done';
      kids.push(el('span', { class: 'ak-i ok', html: ICON.check }), el('span', { class: 'ak-txt' }, what));
      if (!r.undone) kids.push(undoBtn(r));
    } else if (r.suggestions?.length) {
      kids.push(el('span', { class: 'ak-txt lead' }, r.suggest_label === 'Ways to save' ? 'Ways to save:' : 'Closest we have:'));
      for (const sg of r.suggestions.slice(0, 3)) {
        const d = sg.saving != null ? -sg.saving : sg.delta;
        kids.push(el('button', { type: 'button', class: 'ak-opt',
          onmouseenter: () => safe(() => ctx.preview(sg.set)), onmouseleave: () => safe(() => ctx.endPreview()),
          onclick: async () => {
            ownSet = true;
            track('ask_suggestion_tap', { ask_id: r.ask_id, kind: r.suggest_label === 'Ways to save' ? 'save' : 'closest', keys: Object.keys(sg.set || {}) });
            try {
              await ctx.set(sg.set, sg.label, { source: 'chat' });
              show({ ...r, suggestions: [], applied: sg.set, labels: [sg.label.replace(/ · saves.*$/, '')], undone: true });
              (ctx.afterChat || ctx.flash)?.(Object.keys(sg.set));
            } finally { ownSet = false; }
          } }, sg.label.replace(/ · saves.*$/, ''), price(d)));
      }
    }
    if (r.unmet?.length && r.noted) {                    // on Review a note is what the brand asked for
      kids.push(el('span', { class: 'ak-i note', html: ICON.note }),
        el('span', { class: 'ak-txt note' }, `Added as a note for ${r.factory || 'the factory'}`));
    } else if (r.unmet?.length) {                         // we don't have it: say so, change nothing
      kids.push(el('span', { class: 'ak-i no' }, '–'),
        el('span', { class: 'ak-txt no' }, applied ? (r.not_made_short || 'Not available here') : (r.not_made || r.reply)));
    }
    if (!kids.length) kids.push(el('span', { class: 'ak-txt' }, r.reply || 'Noted.'));
    if (applied && r.alternatives?.length) kids.push(el('button', { type: 'button', class: 'ak-undo', onclick: async () => {
      const alt = r.alternatives.shift();
      ownSet = true;
      track('ask_suggestion_tap', { ask_id: r.ask_id, kind: 'another' });
      try { await ctx.set(alt.set, alt.label, { source: 'chat' }); r.labels = [alt.label]; show(r); (ctx.afterChat || ctx.flash)?.(Object.keys(alt.set)); }
      finally { ownSet = false; }
    } }, 'Another'));
    if (r.usecase && !r.undone) kids.push(el('button', { type: 'button', class: 'ak-undo', onclick: () => ctx.leaveProduct?.() }, 'Pick a box type instead'));
    const away = r.usecase ? [] : (ctx.offscreenChanges?.() || []);
    for (const a of away.slice(0, 2)) kids.push(el('button', { type: 'button', class: 'ak-next', onclick: () => ctx.go(a.level) }, `↓ ${a.label}`));
    answer.replaceChildren(...kids);
    answer.classList.add('on');
  }

  form.addEventListener('submit', e => {
    e.preventDefault();
    const text = input.value.trim();
    if (state.busy || (!text && !state.images.length)) return;
    track('ask_sent', { level: state.level, chars: text.length, photos: state.images.length });   // never the text itself
    send({ text, images: state.images },
      state.images.length ? 'Looking at your photo…' : state.level === 'L1' ? 'Picking for you…' : 'One moment…');
  });

  async function send(extra, busyText) {
    if (state.busy) return;
    state.busy = true;
    root.classList.add('busy');
    input.readOnly = true;
    answer.replaceChildren(el('span', { class: 'ak-txt muted' }, busyText));
    answer.classList.add('on');
    try {
      const r = await ctx.api(`/api/briefs/${ctx.brief.id}/ask`, { method: 'POST',
        body: { level: state.level === 'review' ? 'L4' : state.level, focus: state.focus, ...extra } });
      if (!extra.photo) { input.value = ''; state.images = []; drawThumbs(); }
      const { brief, ...lite } = r;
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
    } catch (err) {
      show({ reply: err.status === 429 ? 'One moment, then send it again.' : 'Couldn\'t reach us. Try again.' });
    } finally {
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
      state.level = lvl; input.placeholder = PLACEHOLDER[lvl] || PLACEHOLDER.L4;
      label.textContent = LABEL[lvl] || ''; label.hidden = !LABEL[lvl];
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
