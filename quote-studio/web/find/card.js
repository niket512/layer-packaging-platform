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
export const WA_ICON = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" d="M21 11.5a8.4 8.4 0 0 1-12.3 7.400L3 21l2.100-5.700A8.400 8.400 0 1 1 21 11.500z"/><path fill="currentColor" transform="translate(7.300 6.300) scale(.42)" d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.700c.1 1 .4 1.900.7 2.800a2 2 0 0 1-.5 2.100L8.100 9.900a16 16 0 0 0 6 6l1.300-1.300a2 2 0 0 1 2.100-.400c.9.300 1.800.600 2.800.700a2 2 0 0 1 1.700 2z"/></svg>';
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
