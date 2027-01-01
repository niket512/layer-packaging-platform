/* One maker card, the same on /suppliers/ and /manufacturers/. The page says what it knows (the box types to show, why the
   maker matched, the contact button and the profile link); the card shows what the listing states, and nothing else. */
import { esc } from '/shared/util.js';
import { fmt } from '/find/model.js';
import { MAKES, SHOWN } from '/find/card.js';

const STD_CERT = /\b(ISO|FSC|FSSAI|BRC|SEDEX|BIS|GMP|Halal)\b/i;
export const large = p => /=w320-h320-c$/.test(p.small || '') ? p.small.replace(/=w320-h320-c$/, '=w720-h360-c-rw-l70')
  : /\.(?:jpe?g|webp)(?:$|\?)/i.test(p.url) ? p.url : '';            // a maker's own PNG can weigh megabytes
export const pic = (p, cls = '') => `<a class="${cls}" href="${esc(p.url)}" target="_blank" rel="noopener" title="${esc(p.shows)}"><img src="${esc(large(p) || p.small || p.url)}" alt="${esc(p.shows)}" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.parentNode.remove()"></a>`;
/* on the home screen a maker is one large photo of a box, two lines and the buttons; the rest is in the profile.
   The photo is a box before it's their stock, machines or building; then one that stays sharp at this size; then one of
   the kind picked */
const PREMISES = /machine|building|corrugat(?:or|ion line|ion machine)|printer-slotter|platen|signboard|shop floor|print floor|sample-cutting|paper reels|in their (?:plant|shed)/i;
const STOCK = /stacks? of flat|stacked|on their floor|factory floor|in their (?:store|factory)/i;
const OF_KIND = { rigid: /rigid|magnetic|drawer/i, corrugated: /corrugat|mailer|shipping|kraft/i, carton: /(?<!shipping )carton/i };
/* a maker's photos, best first */
export function rankedPhotos(m, kind) {
  const rank = p => (PREMISES.test(p.shows) ? 8 : STOCK.test(p.shows) ? 4 : 0) + (large(p) ? 0 : 2) + (OF_KIND[kind]?.test(p.shows) === false ? 1 : 0);
  return [...m.photos || []].sort((a, b) => rank(a) - rank(b));
}
/* the listing's own text about itself, with the repeated and yes/no bits cleaned up */
export const cleanAbout = t => {
  // pasted page furniture goes: 'View More', and a review clause ('…Google review, Noida listing'), with its reviewer's name
  const scrub = x => x.replace(/View More/gi, '').replace(/[^.!?|]*Google review[^.!?|]*/gi, '');
  const parts = String(t || '').split(' | ').map(x => scrub(x).trim().replace(/^(yes|no)[.!]\s*/i, '')).filter(x => x.split(/\s+/).length >= 4);
  return [...new Set(parts)].join(' ').replace(/[\s/,;:&-]+$/, '').replace(/([^.!?])$/, '$1.');
};
/* the first sentence or two of what they say about themselves, cut at a word */
const cardAbout = t => {
  const s = cleanAbout(t).replace(/\s+/g, ' ').trim();                 // the same cleaning as the profile
  if (!s) return '';
  if (s.length <= 220) return s;
  const cut = s.slice(0, 220), end = cut.lastIndexOf('. ');
  return end > 80 ? cut.slice(0, end + 1) : cut.replace(/\s+\S*$/, '') + '…';
};

/* m: the maker; moq: {v, stated} or null; kind: the box kind for the photos ('' for all); types: the box types to name;
   why: a line on what matched (or ''); contact: the WhatsApp or call button html; link: the profile link */
export function makerCard({ m, moq = null, kind = '', types = [], why = '', contact = '', link }) {
  const photos = rankedPhotos(m, kind);
  // a row of what the listing gives: rating, minimum order, standard certificates. A cell appears only when it has a value
  const certs = [...new Set((m.certs || m.details?.certs || []).map(c => c.match(STD_CERT)?.[1].toUpperCase()).filter(Boolean))];
  // what the listing states, in the order a buyer reads it: rating, minimum order, staff, capacity, certificates
  const d = m.details || {};
  const kpis = [
    m.rating ? ['Rating', `★ ${m.rating}`, m.reviews ? `${fmt(m.reviews)} reviews` : ''] : null,
    moq ? ['Min order', `${fmt(moq.v)} ${moq.v === 1 ? 'piece' : 'pieces'}`, moq.stated ? '' : 'est.'] : null,
    d.staff ? ['Staff', d.staff, ''] : null,
    d.capacity ? ['Capacity', d.capacity, ''] : null,
    certs.length ? ['Certified', certs.join(' · '), ''] : null,
  ].filter(Boolean);
  const about = cardAbout(d.about);
  const served = (m.clients || []).filter(Boolean);
  const warns = m.warns || [];
  // two or more photos of their work make a strip of three; one photo fills the frame
  const media = photos.length >= 2 ? `<div class="strip">${photos.slice(0, 3).map(q => pic(q)).join('')}</div>` : photos.length ? pic(photos[0], 'cover') : '';
  return `<li>${media}
    <div class="cbody">
      <div class="ctop"><div><b><button type="button" class="mname" data-act="profile" data-v="${m.id}">${esc(m.name)}</button></b><span class="sub">${esc([m.area, m.city].filter(Boolean).join(' · '))}</span></div></div>
      ${kpis.length ? `<dl class="kpis n${kpis.length}">${kpis.map(([l, v, n]) => `<div><dt>${l}</dt><dd>${esc(v).replace('★', '<b class="star">★</b>')}${n ? ` <i>${esc(n)}</i>` : ''}</dd></div>`).join('')}</dl>` : ''}
      ${types.length ? `<div class="cats">${types.slice(0, SHOWN).map(t => `<span>${MAKES(t)}</span>`).join('')}${types.length > SHOWN ? `<span>+${types.length - SHOWN}</span>` : ''}</div>` : ''}
      ${about ? `<p class="about">${esc(about)}</p>` : ''}
      ${served.length ? `<p class="served"><b>Brands served:</b> ${esc(served.slice(0, 4).join(', '))}${served.length > 4 ? ` +${served.length - 4} more` : ''}</p>` : ''}
      ${m.praise ? `<p class="praise"><b>Buyers praise:</b> ${esc(m.praise)}</p>` : ''}
      ${warns.length ? `<p class="warn">Buyer reviews warn: ${esc(warns.join(', ').toLowerCase())}</p>` : ''}
      ${why ? `<p class="why">${esc(why)}</p>` : ''}
    </div>
    <div class="card-acts">${contact}<div class="row2"><a class="btn sm${m.whatsapp ? ' ghost' : ''}" href="${esc(link)}">Profile</a></div></div></li>`;
}
