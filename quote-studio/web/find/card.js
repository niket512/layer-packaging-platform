/* One maker, drawn the same on /find/ and /suppliers/: who, three facts to compare, what they make. Only what the
   list holds: a figure we worked out says "est.", and one nobody stated says "Ask". */
import { esc } from '/shared/util.js';
import { fmt } from './model.js';
import { TYPE_WORDS } from './directory.js';

export const days = l => {
  const a = l?.lo ?? l?.hi, b = l?.hi ?? l?.lo;
  return a == null ? 'Ask' : `${a === b ? a : `${a}–${b}`} days${l.stated ? '' : ' est.'}`;
};
export const initials = n => n.replace(/\(.*?\)/g, '').split(/\s+/).filter(w => /^[a-z0-9]/i.test(w)).slice(0, 2).map(w => w[0].toUpperCase()).join('');
export const MAKES = t => { const w = TYPE_WORDS[t]?.[1] || `${t.replace(/_/g, ' ')}${t.endsWith('s') ? '' : 's'}`; return `${w[0].toUpperCase()}${w.slice(1)}`; };
export const SHOWN = 3;                                                     // box types named on a card
/* the WhatsApp mark: a speech bubble with a handset in it */
export const WA_ICON = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path fill="currentColor" d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413Z"/></svg>';
export const contactTag = (m, how) => `data-contact="${how}" data-maker="${m.id}" target="_blank" rel="noopener"`;
export const portfolioLink = m => m.portfolio ? `<a class="btn sm ghost" ${contactTag(m, 'portfolio')} href="${esc(m.portfolio)}">Portfolio ↗</a>` : '';
export const nameLink = m => m.website ? `<a ${contactTag(m, 'website')} href="${esc(m.website)}">${esc(m.name)}</a>` : esc(m.name);
/* Google's photos as WebP: half the size or less, which a phone on mobile data shows sooner */
const light = url => url.replace(/=w320-h320-c$/, '=w320-h320-c-rw-l75');
export const shotsOf = m => m.photos ? `<div class="shots">${m.photos.map(p => `<a href="${esc(p.url)}" target="_blank" rel="noopener" title="${esc(p.shows)}${p.by ? ` · Photo: ${esc(p.by)}, Google Maps` : ''}"><img src="${esc(light(p.small || p.url))}" alt="${esc(p.shows)}" loading="lazy" decoding="async" referrerpolicy="no-referrer"></a>`).join('')}</div>` : '';
/* what is known of them; what isn't is left off */
export function facts(m, moq, p) {
  const stat = (label, value, note = '', cls = '') => `<div class="${cls}"><dt>${label}</dt><dd>${value}${note ? ` <i>${note}</i>` : ''}</dd></div>`;
  const lead = p?.lead_days ? `${Math.ceil(p.lead_days)} days` : days(m.lead);
  return `<dl class="facts">${m.rating ? stat('Google rating', m.rating, `/5 (${fmt(m.reviews)})`, 'rate') : ''}
    ${moq?.v != null ? stat('Min order', fmt(moq.v), moq.stated ? '' : 'est.') : ''}
    ${lead === 'Ask' ? '' : stat('Lead time', lead.replace(' est.', ''), p?.lead_days || m.lead.stated ? '' : 'est.')}</dl>`;
}
export const whoHead = m => `<header><span class="logo" aria-hidden="true">${esc(initials(m.name))}</span><div><b>${nameLink(m)}</b>
    <span class="sub">${esc([m.area, m.city, m.since && `Since ${m.since}`].filter(Boolean).join(' · '))}</span></div></header>`;
export const offers = m => [m.design && '✓ Design help', m.samples && '✓ Samples', m.delivery && '✓ Delivery'].filter(Boolean).join(' &nbsp; ');
export const typesOf = (m, q) => Object.keys(m.types).sort((a, b) => q.types.includes(b) - q.types.includes(a));
/* what is known of them, under their name and photos */
export function cardBody(m, moq, types, p) {
  return `${facts(m, moq, p)}
    <span class="cap">${m.known ? 'Known for' : 'Makes'}</span>
    <div class="cats">${m.known ? m.known.map(t => `<span>${esc(t)}</span>`).join('')
      : `${types.slice(0, SHOWN).map(t => `<span>${MAKES(t)}</span>`).join('')}${types.length > SHOWN ? `<span>+${types.length - SHOWN}</span>` : ''}`}</div>
    ${offers(m) ? `<span class="has">${offers(m)}</span>` : ''}
    ${m.warns.length ? `<small class="warn">Buyer reviews warn: ${esc(m.warns.join(', ').toLowerCase())}</small>` : ''}`;
}
/* E: the studio's enums, for the printing methods' names */
export function profileRows(m, types, E) {
  const rows = [['Known for', m.known?.join(' · ')], ['Makes', types.map(MAKES).join(', ')],
    ['Praise', m.praise], ['Complaints', m.complaints], ['Buyers warn', m.warns.join(', ')],
    ['Machines', m.machines?.join(' · ')], ['Printing', m.print?.map(x => E.print_method[x]?.split(',')[0] || (x === 'uv' ? 'UV' : x)).join(', ')],
    ['Samples', m.samples], ['Design help', m.design], ['Delivery', m.delivery], ['Certificates', m.certs?.join(', ')],
    ['Brands on their site', m.clients?.join(', ')]].filter(([, v]) => v);
  return `<dl class="rows">${rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v[0].toUpperCase() + v.slice(1))}</dd></div>`).join('')}</dl>
    ${m.praise || m.complaints ? '<p class="small muted">Praise and complaints are our summary of their Google reviews.</p>' : ''}`;
}
