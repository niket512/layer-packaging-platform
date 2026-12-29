/* The questions, asked as Quote Studio's brand page asks them: Made of → Box type & design → Look & order →
   Material & size → Review, one step at a time, with picture cards. There is no price on a choice (many makers, no
   general figure): each maker's quote is on their card, after Review. ★ is our pick; a design is never picked. */
import { esc } from '/shared/util.js';
import { fmt, USED, EXTRAS, FEATURES } from './model.js';
import { TYPE_WORDS } from './directory.js';

export const STEPS = [['made', 'Made of'], ['design', 'Box type & design'], ['look', 'Look & order'], ['size', 'Material & size'], ['review', 'Review']];
const MADE = { corrugated: ['Corrugated', 'Strong for shipping', '0427'], carton: ['Mono carton', 'Printed retail cartons', 'TUCK'], rigid: ['Rigid', 'Premium gift boxes', 'R-LID'] };
export const LOOKS = { none: 'No print', logo: 'Logo, 1–2 colours', full: 'Full colour' };
const FINISH_HINT = { none: '', matte_lam: 'Soft, no glare', gloss_lam: 'Shiny, colours pop', varnish: 'Light sheen, low cost', soft_touch: 'Velvet feel' };
const SWATCH = { none: 'none', matte_lam: 'matte', gloss_lam: 'gloss', varnish: 'varnish', soft_touch: 'soft' };
const LAMINATED = ['matte_lam', 'gloss_lam', 'soft_touch', 'thermal', 'pet_lam'];
/* the box types an uploaded design can be, by what it's made of, each with a picture */
export const OWN_TYPES = { corrugated: ['mailer', 'shipping', 'food', 'tray_sleeve', 'die_cut'], carton: ['mono', 'food', 'tray_sleeve'], rigid: ['rigid'] };
const TYPE_ART = { mailer: '0427', shipping: '0201', mono: 'TUCK', rigid: 'R-LID', food: 'CAKE', tray_sleeve: '0503', die_cut: '0448' };
const SHOWN = 6;                                                     // designs before "Show all"
const cap = t => t[0].toUpperCase() + t.slice(1);

export function makeSteps(h) {
  const { S, UI, press, val, part } = h;
  const E = () => h.E();
  const star = (k, v) => String(S.star?.[k]) === String(v) ? '<em class="st-rec">★ Recommended</em>' : '';
  const sec = (title, body, more = '') => `<section class="st-sec"><h3>${title}</h3>${body}${more}</section>`;
  const why = key => { const p = part(key); return p?.why ? `<p class="st-why">${esc(p.why)}</p>` : ''; };
  const chips = (list) => `<div class="st-chips">${list.join('')}</div>`;
  const chip = (act, v, on, label, extra = '') => press(act, v, on, `${esc(label)}${extra}`, 'st-chip');
  const card = (act, v, on, inner, cls = '') => press(act, v, on, inner, `st-card ${cls}`);
  const chose = (k, v) => String(S.f[k]) === String(v);             // the ring is their choice; the star is our pick
  const opts = (k, list, label, desc = () => '') => `<div class="st-grid">${list.map(v =>
    card('set', `${k}:${v}`, chose(k, v), `<b>${esc(label(v))}</b>${desc(v) ? `<small>${esc(desc(v))}</small>` : ''}${star(k, v)}`)).join('')}</div>`;
  const picks = (k, list, label) => chips(list.map(v => chip('set', `${k}:${v}`, chose(k, v), label(v), star(k, v))));
  const LEFT = '<p class="st-why">Tap one to fix it. Left alone, each maker quotes their usual, and their card says which.</p>';
  const next = (to, label = 'Continue') => `<div class="st-next">${press('next', to, false, `${label} →`, 'btn')}</div>`;
  const material = () => h.material();

  /* which step is on screen: nothing past the design until there is one */
  const at = () => {
    const want = S.at || 'made';
    return !S.own && !h.hasDesign() && !['made', 'design'].includes(want) ? 'design' : want;
  };
  const done = k => k === 'made' ? !!(S.f.material || S.f.design) : k === 'design' ? (S.own ? !!S.own.type : h.hasDesign())
    : k === 'look' ? !!S.f.print_look || STEPS.findIndex(s => s[0] === at()) > 2 : k === 'size' ? h.sizeOk() : !!S.f.quantity;
  const told = k => !done(k) ? '' : k === 'made' ? MADE[material()][0] : k === 'design' ? (S.own ? cap(TYPE_WORDS[S.own.type][0]) : h.design().name)
    : k === 'look' ? LOOKS[h.look()] : k === 'size' ? h.sized(h.dims()) : `${fmt(S.f.quantity)} boxes`;
  const nav = now => `<nav class="st-nav" aria-label="Steps">${STEPS.map(([k, label], i) => press('at', k, k === now,
    `<i>${done(k) && k !== now ? '✓' : i + 1}</i><span>${label}<small>${esc(told(k))}</small></span>`, done(k) ? 'done' : '')).join('')}</nav>`;

  /* 1 · made of */
  function made() {
    return `${S.own?.failed ? `<p class="st-warn">${esc(S.own.failed.replace(/\.?$/, '.'))} Pick what it is made of.</p>` : ''}${h.closeChips()}<div class="st-pics three">${Object.keys(MADE).filter(m => h.options().materials[m]).map(m => card('made', m, S.f.material === m,
      `<span class="thumb" data-thumb="${MADE[m][2]}"></span><b>${MADE[m][0]}</b><small>${MADE[m][1]}</small>${star('material', m)}`)).join('')}</div>
      ${why('material')}${h.cost('material')}`;
  }

  /* 2 · box type and design; an uploaded design only needs its box type */
  const useRows = () => `${sec('Used for', chips(Object.entries(USED).map(([k, v]) => chip('need', `usage:${k}`, (val('usage') || S.rec.usage) === k, v))))}
    ${sec('Packed weight', chips(Object.entries(E().weight_band).map(([k, v]) => chip('weight', k, (S.answers.weight || h.question('weight')?.value) === k, v))))}`;
  function ownDesign() {
    const o = S.own, r = o.read;
    const rows = [['For', r.for], ['Board', r.board], ['Paper', r.paper], ['Print', r.print], ['Finish', r.finish], ['Insert', r.insert],
      ['Features', r.features.join(', ')], ['Die', r.custom_die ? 'Custom shape. The maker draws it and sends a sample.' : '']].filter(([, v]) => v);
    const types = OWN_TYPES[material()];
    return `<div class="files">${o.names.map(n => `<span>${esc(n)}</span>`).join('')}</div>
      ${o.failed ? `<p class="st-warn">${esc(o.failed)}</p>` : ''}
      ${rows.length ? `<dl class="st-rows">${rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>` : ''}
      ${sec('Box type', `<div class="st-pics">${types.map(t => card('type', t, o.type === t,
        `<span class="thumb" data-thumb="${TYPE_ART[t]}"></span><b>${cap(TYPE_WORDS[t][0])}</b>`)).join('')}</div>`)}
      ${useRows()}${o.type ? next('look') : ''}`;
  }
  function design() {
    if (S.own) return ownDesign();
    const mat = material(), inMat = f => h.inFamily(f).filter(d => h.makes(mat, d.code) && !S.rec.undrawable?.includes(d.code));
    const fams = h.families().filter(k => inMat(k).length);
    const picked = UI.family || (h.hasDesign() ? h.design().family : h.designs()[S.rec.designs[0]?.code]?.family);
    const family = fams.includes(picked) ? picked : fams[0];
    const order = S.rec.designs.map(d => d.code), rank = c => { const i = order.indexOf(c); return i < 0 ? order.length : i; };
    const all = inMat(family).sort((a, b) => rank(a.code) - rank(b.code));
    const list = UI.allDesigns ? all : all.slice(0, SHOWN);
    return `<div class="st-pics fams">${fams.map(k => card('family', k, k === family,
      `<span class="thumb" data-thumb="${h.familyOf(k).hero}"></span><b>${h.familyOf(k).label}</b>`)).join('')}</div>
      ${useRows()}
      ${sec('Design', `<div class="st-pics">${list.map(d => card('design', d.code, S.f.design === d.code,
        `<span class="thumb" data-thumb="${d.code}"></span><b>${esc(d.name)}</b>`)).join('')}</div>`,
        all.length > SHOWN ? press('allDesigns', '', UI.allDesigns, UI.allDesigns ? 'Show fewer' : `Show all ${all.length}`, 'link') : '')}
      ${h.cost('design')}${h.hasDesign() ? next('look') : ''}`;
  }

  /* 3 · look and order */
  function look() {
    const o = h.options().materials[material()], now = h.look(), method = val('print_method');
    const methods = o.prints.filter(x => x !== 'none');
    const extras = [...h.options().extras.map(v => ['extras', v, EXTRAS[v]]), ...Object.keys(FEATURES).map(v => ['features', v, FEATURES[v]])];
    const all = h.options().finishes, finishes = UI.allFinishes ? all : all.filter(f => f in SWATCH || f === val('finish'));
    return `${sec('Print look', `<div class="st-pics three">${Object.entries(LOOKS).map(([k, label]) => card('set', `print_look:${k}`, now === k,
        `<span class="art3d" data-art="look:${k}"></span><b>${label}</b>${star('print_look', k)}`)).join('')}</div>`)}
      ${now === 'none' ? '' : `${sec('Print with', picks('print_method', methods, m => E().print_method[m].split(',')[0]), LEFT + why('print_method') + h.cost('print_method'))}
        ${['flexo', 'offset', 'digital'].includes(method) ? sec('Brand colour', chips([chip('pantone', '', !!val('pantone'), 'Exact brand colour')])) : ''}
        ${now === 'logo' ? sec('Logo colours', picks('print_colours', [1, 2], n => `${n} colour${n > 1 ? 's' : ''}`)) : ''}
        ${sec('Print sides', `<div class="st-pics two">${Object.entries(E().print_sides).map(([k, label]) => card('set', `print_sides:${k}`, (val('print_sides') || 'outside') === k,
          `<span class="art3d" data-art="side:${k}"></span><b>${esc(label)}</b>`)).join('')}</div>`)}`}
      ${sec('Finish', `<div class="st-pics">${finishes.map(f => card('set', `finish:${f}`, (val('finish') || 'none') === f,
        `<span class="st-swatch fin-${SWATCH[f] || 'none'}"><i></i></span><b>${esc(f === 'none' ? 'No finish' : E().finish[f].replace(' lamination', ''))}</b><small>${FINISH_HINT[f] || ''}</small>`)).join('')}</div>`,
        (all.length > finishes.length || UI.allFinishes ? press('allFinishes', '', UI.allFinishes, UI.allFinishes ? 'Show fewer' : 'More finishes', 'link') : '') + h.cost('finish'))}
      ${material() === 'carton' && LAMINATED.includes(val('finish')) ? sec('Lamination sides', chips(Object.entries(E().lam_sides).map(([k, v]) => chip('set', `lam_sides:${k}`, (val('lam_sides') || 'outside') === k, v)))) : ''}
      ${sec('Special touches', chips(extras.map(([k, v, label]) => chip('toggle', `${k}:${v}`, (val(k) || []).includes(v), label))), h.cost('extras', 'features'))}
      ${next('size')}`;
  }

  /* 4 · material and size */
  function boards() {
    const mat = material(), o = h.options().materials[mat];
    if (mat === 'rigid') return `${LEFT}${sec('Board thickness', opts('greyboard_mm', o.greyboard_mm, v => `${v} mm`), why('board') + h.cost('board'))}
      ${sec('Wrap', opts('wrap', o.wrap, v => E().wrap[v]))}
      ${sec('Inside', picks('inside_wrap', Object.keys(E().inside_wrap), v => E().inside_wrap[v]))}
      ${sec('Closure', picks('closure', o.closure, v => E().closure[v]))}`;
    if (!h.fluted()) {
      const board = val('carton_board') || Object.keys(o.carton_boards)[0];
      return `${LEFT}${o.backing.length > 1 ? sec('Backing', opts('backing', o.backing, v => E().backing[v])) : ''}
        ${sec('Board', opts('carton_board', Object.keys(o.carton_boards), v => E().carton_board[v]), why('board') + h.cost('board'))}
        ${sec('Weight of card', picks('carton_gsm', o.carton_boards[board] || [], v => `${v} GSM`))}`;
    }
    const ply = +(val('ply') || 3), flutes = o.flute.filter(x => (x.length === 1 ? 3 : x.length === 2 ? 5 : 7) === ply);
    const grades = ['standard', 'medium', 'heavy', 'extra_heavy'].filter(x => o.strength.includes(x));
    const shades = Object.keys(E().kraft_shade || {}), shade = !S.f.board_colour ? '' : S.f.board_colour === 'kraft' ? S.f.kraft_shade || 'natural' : S.f.board_colour;
    const colours = o.board_colour.flatMap(c => c !== 'kraft' || !shades.length ? [[c, E().board_colour[c]]]
      : shades.map(k => [k, k === 'natural' ? 'Kraft · natural brown' : `Kraft · ${E().kraft_shade[k].toLowerCase()}`]));
    return `${LEFT}${mat === 'carton' && o.backing.length > 1 ? sec('Backing', opts('backing', o.backing, v => E().backing[v])) : ''}
      ${sec('Material', opts('ply', o.ply, v => `${v}-ply`), why('board') + (part('board')?.spec ? `<p class="st-spec">${esc(part('board').spec)}</p>` : '') + h.cost('board'))}
      ${sec('Strength', opts('strength', grades, v => `${E().strength[v].split(' (')[0]} paper`, v => E().strength[v].split(' (')[1]?.replace(')', '') || ''))}
      ${sec('Board colour', `<div class="st-grid">${colours.map(([v, label]) => card('shade', v, shade === v, `<b>${esc(label)}</b>${v === 'natural' ? star('board_colour', 'kraft') : star('board_colour', v)}`)).join('')}</div>`)}
      ${flutes.length > 1 ? sec('Flute (thickness)', opts('flute', flutes, v => `${v}-flute`)) : ''}`;
  }
  /* a size their file gave as the outside, still as it came */
  const outside = () => S.own?.read.size_is === 'outside' && String(S.own.read.size_mm?.map(Number)) === String(S.f.inner_dims);
  const which = () => outside() ? 'outside, from your file: check it' : 'inside';
  function size() {
    return `${h.sizeField()}
      <p class="${h.sizeOk() ? 'st-why' : 'st-warn'}">${!h.sizeOk() ? 'Enter your size to go on.' : outside() ? 'Your file gives the outside size: check the inside.' : '✓ Your size'}</p>
      ${boards()}${h.strength()}${S.rec.note ? `<p class="st-warn">${esc(S.rec.note)}</p>` : ''}
      ${next('review', 'Review')}`;
  }

  /* 5 · review: the drawing, how many, and every answer with a way back to it */
  function review() {
    const mat = material(), touches = [...(val('extras') || []).map(k => EXTRAS[k]), ...(val('features') || []).map(k => FEATURES[k])];
    const name = S.own ? S.own.read.what || (S.own.type ? cap(TYPE_WORDS[S.own.type][0]) : 'Your design') : h.design().name;
    const rows = [
      ['design', 'Box', name], ['made', 'Made of', MADE[mat][0]], ['size', 'Size', h.sizeOk() ? `${h.sized(h.dims())} ${which()}` : 'Not given'],
      ['size', 'Board', ['ply', 'flute', 'strength', 'carton_board', 'carton_gsm', 'greyboard_mm'].some(k => S.f[k] !== undefined) ? [part('board')?.value, part('board')?.spec].filter(Boolean).join(' · ')
        : `Maker’s usual. We suggest ${part('board')?.value || 'the lightest that holds'}`],
      ['look', 'Print', h.look() === 'none' ? LOOKS.none : `${LOOKS[h.look()]}${S.f.print_method ? `, ${E().print_method[S.f.print_method].split(',')[0].toLowerCase()}` : ''}`],
      ['look', 'Finish', val('finish') && val('finish') !== 'none' ? E().finish[val('finish')] : 'No finish'],
      ['look', 'Special touches', touches.join(', ') || 'None'],
      ['design', 'Used for', USED[val('usage') || S.rec.usage]], ['design', 'Packed weight', E().weight_band[S.answers.weight || h.question('weight')?.value]],
    ].filter(([, , v]) => v);
    return `<div class="st-review">${S.own || !h.sizeOk() ? '' : '<div class="st-die" id="revdie"></div>'}
        <b class="st-name">${esc(name)}</b>${h.sizeOk() ? `<span class="muted">${h.sized(h.dims())} ${which()}</span>` : ''}</div>
      ${sec('Quantity', `<div class="st-chips">${[500, 1000, 2000, 5000].map(v => chip('need', `quantity:${v}`, S.f.quantity === v, fmt(v))).join('')}<input class="qty" id="q-quantity" data-num="quantity" type="number" inputmode="numeric" min="50" step="50" placeholder="Other" aria-label="Number of boxes" value="${S.f.quantity || ''}"></div>`)}
      <dl class="st-rows">${rows.map(([step, k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd>${press('at', step, false, '✎', 'st-edit', `aria-label="Change ${k.toLowerCase()}"`)}</div>`).join('')}</dl>
      ${S.phase === 'results' ? press('toMakers', '', false, 'See the makers and their quotes ↓', 'btn') : `<p class="st-warn">${!h.sizeOk() ? 'Enter your size to see makers.' : !S.f.quantity ? 'Pick how many to see makers and their quotes.' : S.own && !S.own.type ? 'Pick the box type to see makers.' : ''}</p>`}`;
  }

  return {
    at,
    number: () => STEPS.findIndex(s => s[0] === at()) + 1,
    html(busy) {
      const now = at(), title = STEPS.find(s => s[0] === now)[1];
      return `<div class="card st ${busy ? 'busy' : ''}">${nav(now)}<h2>${title}</h2>${({ made, design, look, size, review })[now]()}</div>`;
    },
  };
}
