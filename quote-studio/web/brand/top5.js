// 22 Dec: marketplace mode, last step. Review shows the manufacturers that make the brand's box, ranked, each with its own
// quote (GET /api/briefs/<id>/top); the brand ticks the ones to ask (POST /api/briefs/<id>/submit {makers: [...]}).
// The box itself is described once, above, by Review: a card carries only the manufacturer, its price and what differs.
import { tellParent, track } from './track.js';
const fmtN = n => Number(n).toLocaleString('en-IN');
const place = m => [...new Set([m?.area, m?.city].filter(Boolean))].join(', ');
const BASIS = { factory: 'Factory’s own rates', snaplogo: 'Snaplogo rates, factory confirms' };

// kept across Review's redraws (a quantity or pick change redraws the step and asks /top again)
const ticks = {};          // brief id -> { set: Set of maker ids, touched: bool }
const sentTo = {};         // brief id -> [{ id, name }] already sent from this page
const sentNone = {};       // brief id -> true once sent to the Snaplogo team (no manufacturer ticked)
const stateFor = {};       // brief id -> the state chip picked ('ALL' or a code); 22 Dec (user): a state filter

export function renderTop(ctx, { id, commitTyped, typed } = {}) {
  const { el } = ctx;
  const root = el('section', { class: 'tp', 'aria-label': 'Manufacturers for your box' });
  const chipsBox = el('div', { class: 'tp-states', role: 'group', 'aria-label': 'Where the manufacturer is' });
  const list = el('div', { class: 'tp-wrap' }, el('div', { class: 'lk-skel' }, el('i'), el('i')));
  root.append(chipsBox, list);
  // the state chips: All India, then each state with its number of manufacturers; the brand's own state says "near you"
  const chips = top => {
    const cur = top.state || 'ALL', all = (top.states || []).reduce((n, s) => n + s.makers, 0);
    const chip = (code, label) => el('button', { type: 'button', class: 'tp-chip' + (cur === code ? ' on' : ''), 'aria-pressed': String(cur === code),
      onclick: () => { if (cur === code) return; stateFor[id] = code; list.replaceChildren(el('div', { class: 'lk-skel' }, el('i'), el('i'))); load(); } }, label);
    chipsBox.replaceChildren(...((top.states || []).length > 1 ? [chip('ALL', `All India (${all})`),
      ...top.states.map(s => chip(s.code, `${s.name} (${s.makers})${s.code === top.brand_state ? ' · near you' : ''}`))] : []));
  };
  const load = () => ctx.api(`/api/briefs/${id}/top${stateFor[id] && stateFor[id] !== 'ALL' ? `?state=${encodeURIComponent(stateFor[id])}` : ''}`).then(top => {
    chips(top);
  const tk = ticks[id] || (ticks[id] = { set: new Set(), touched: false });
  const bar = st => ctx.sendReady?.({ market: true, ...st });

    if (top.sent && !sentTo[id] && !sentNone[id]) {          // sent before this page loaded: the server remembers (market_sent)
      if (top.sent.to_team) sentNone[id] = true;
      else sentTo[id] = (top.sent.makers || []).map(mid => ({ id: mid, name: (top.cards || []).find(c => c.maker.id === mid)?.maker.name || 'a manufacturer' }));
    }
    const sent = sentTo[id] || [];
    const sentIds = new Set(sent.map(s => s.id));
    const cards = (top.cards || []).slice(0, 5);
    const body = [];
    const banner = () => (sent.length || sentNone[id]) ? el('p', { class: 'tp-sent', role: 'status' },
      sentNone[id] ? 'Sent to the Snaplogo team. We’ll find a factory and keep you posted on WhatsApp.'
        : `Sent to ${sent.length} manufacturer${sent.length > 1 ? 's' : ''}: ${sent.map(s => s.name).join(', ')}. They’ll confirm their prices; we’ll keep you posted on WhatsApp.`) : null;

    if (!top.ready) {
      body.push(el('p', { class: 'tp-need' }, 'Still needed: ', el('b', {}, (top.missing || []).join(', '))));
      bar({ disabled: true, n: 0, send: null });
      list.replaceChildren(...body);
      return;
    }

    if (!cards.length) {
      const already = !!sentNone[id];
      const msg = el('p', { class: 'tp-none' }, top.message || 'No manufacturer on Snaplogo makes this yet. Send it to us: we\u2019ll find a factory.');
      const btn = el('button', { type: 'button', class: 'btn lg tp-go', disabled: already ? true : null }, already ? 'Sent to Snaplogo \u2713' : 'Send it to Snaplogo');
      btn.addEventListener('click', () => submit([], btn, () => { sentNone[id] = true; ctx.toast('Sent. We\u2019ll find a factory and keep you posted.'); }));
      list.replaceChildren(...[banner(), msg, el('div', { class: 'tp-act' }, btn)].filter(Boolean));
      bar({ disabled: already, n: 0, none: true, sent: already, send: () => btn.click() });
      return;
    }

    // ticks: the first card pre-ticked until the brand touches one; ones already sent stay ticked but locked
    const live = new Set(cards.map(c => c.maker.id));
    if (!tk.touched) { tk.set = new Set([cards[0].maker.id]); }
    for (const x of [...tk.set]) if (!live.has(x)) tk.set.delete(x);
    const pickable = () => [...tk.set].filter(x => !sentIds.has(x));

    const btn = el('button', { type: 'button', class: 'btn lg tp-go' });
    const draw = () => {
      const n = pickable().length;
      btn.textContent = n ? `Request quotes (${n})` : sentIds.size ? 'Sent ✓' : 'Request quotes (0)';
      btn.disabled = n === 0;
      bar({ disabled: n === 0, n, sent: !n && !!sentIds.size, send: () => btn.click() });
    };
    const card = c => {
      const m = c.maker, on = tk.set.has(m.id), was = sentIds.has(m.id);
      const box = el('input', { type: 'checkbox', class: 'tp-tick', checked: on || was ? true : null, disabled: was ? true : null,
        'aria-label': `Request a quote from ${m.name}` });
      box.addEventListener('change', () => {
        tk.touched = true;
        box.checked ? tk.set.add(m.id) : tk.set.delete(m.id);
        node.classList.toggle('on', box.checked);
        draw();
      });
      const bits = [c.lead_days != null ? `Ready in ${Math.ceil(c.lead_days)} working days` : null,
        c.below_min ? 'Below their minimum: they review it' : c.min_qty ? `Minimum ${fmtN(c.min_qty)} boxes` : null].filter(Boolean);
      const node = el('label', { class: 'tp-card' + (on || was ? ' on' : '') + (c.exact ? '' : ' near') },
        box,
        el('div', { class: 'tp-body' },
          c.recommended ? ctx.recTag(c.reason) : null,
          el('div', { class: 'tp-head' }, el('b', { class: 'tp-name' }, m.name), place(m) ? el('span', { class: 'tp-place' }, place(m)) : null),
          el('div', { class: 'tp-price' }, el('b', { class: 'num' }, ctx.inr(c.landed_per_box, 2)), el('span', {}, ' a box, all-in')),
          el('div', { class: 'tp-tot muted small' }, `${ctx.inr(c.order_total, 0)} for ${fmtN(top.qty)} boxes + GST`),
          !c.exact && c.diffs?.length ? el('ul', { class: 'tp-diffs' }, c.diffs.map(d => el('li', {}, d))) : null,
          bits.length ? el('div', { class: 'tp-meta small' + (c.below_min ? ' warn' : '') }, bits.join(' · ')) : null,
          el('div', { class: 'tp-basis muted small' }, BASIS[c.basis] || BASIS.snaplogo),
          was ? el('div', { class: 'tp-wassent small' }, 'Sent ✓') : null));
      return node;
    };

    const exact = top.exact ?? cards.filter(c => c.exact).length;
    body.push(banner());
    body.push(el('div', { class: 'tp-h' }, el('h3', {}, exact < 5 ? (exact ? `${exact} manufacturer${exact > 1 ? 's' : ''} make${exact > 1 ? '' : 's'} this box`
      : 'No manufacturer makes this exact box yet') : 'Manufacturers for your box'),
      el('span', { class: 'muted small' }, exact ? 'Tick the ones to ask for a quote' : 'Closest matches below. Tick the ones to ask')));
    body.push(el('div', { class: 'tp-list' }, cards.map(card)));
    body.push(el('div', { class: 'tp-act' }, btn));
    body.push(el('p', { class: 'muted small tp-foot' }, 'They confirm their prices; we’ll keep you posted on WhatsApp.'));
    list.replaceChildren(...body.filter(Boolean));

    btn.addEventListener('pointerdown', ev => { if (typed?.()) ev.preventDefault(); });
    btn.addEventListener('click', () => {
      if (btn.disabled) return;
      if (typed?.() && commitTyped?.()) return;                      // a quantity typed but not yet saved: save it, the list redraws
      const ids = pickable();
      submit(ids, btn, () => {
        const names = new Map(cards.map(c => [c.maker.id, c.maker.name]));
        sentTo[id] = [...sent, ...ids.map(x => ({ id: x, name: names.get(x) || x }))];
      });
    });
    draw();
  }).catch(err => { list.replaceChildren(el('div', { class: 'error-box' }, err.message)); bar({ disabled: true, n: 0, send: null }); });
  load();

  // one submit for the list and for "send it to Snaplogo" ({makers: []}); the server's "sent" names who got it
  async function submit(ids, btn, remember) {
    const prev = btn.textContent;
    btn.disabled = true; btn.textContent = 'Sending…';
    bar({ disabled: true, busy: true, n: ids.length, send: null });
    try {
      const body = { makers: ids };
      const nb = await ctx.api(`/api/briefs/${id}/submit`, { method: 'POST', body });
      remember();
      if (ids.length && Array.isArray(nb.sent) && nb.sent.length) {            // the server's names win; earlier sends stay
        const got = new Map((sentTo[id] || []).map(x => [x.id, x.name]));
        for (const x of nb.sent) got.set(x.id, x.name);
        sentTo[id] = [...got].map(([i, name]) => ({ id: i, name }));
      }
      tellParent('quote_sent'); track('send_click', { market: true, makers: ids.length });
      if (ids.length) ctx.toast(`Sent to ${ids.length} manufacturer${ids.length > 1 ? 's' : ''}.`);
      if (typeof ctx.refresh === 'function') ctx.refresh(nb, undefined, 'send');
    } catch (err) {
      btn.disabled = false; btn.textContent = prev;
      bar({ disabled: false, n: ids.length, send: () => btn.click() });
      ctx.toast(err.message);
    }
  }
  return root;
}
