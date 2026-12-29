/* The Meta pixel on /find/ and /suppliers/, so ads can be shown to people likely to search or to message a maker.
   Off until PIXEL_ID is filled in (Meta Events Manager > Data sources), and never on a browser marked as ours.
   Meta is told only that these happened: no maker, box, message or file. */
export const PIXEL_ID = '';

/* what track.js counts -> Meta's standard event */
export function metaEvent(name, props = {}) {
  if (name === 'find_visit') return 'PageView';
  if (name === 'find_click' && (props.act === 'message' || props.act === 'upload')) return 'Search';
  if (name === 'find_click' && props.act === 'profile') return 'ViewContent';
  if (name === 'maker_contact' && (props.how === 'whatsapp' || props.how === 'call')) return 'Contact';
  return null;
}

const sent = new Set();                                      // once a page load, so a count is a count of people

function load(id) {
  if (window.fbq) return;
  const q = window.fbq = function () { q.callMethod ? q.callMethod.apply(q, arguments) : q.queue.push(arguments); };
  window._fbq = q; q.push = q; q.loaded = true; q.version = '2.0'; q.queue = [];
  const s = document.createElement('script');
  s.async = true; s.src = 'https://connect.facebook.net/en_US/fbevents.js';
  document.head.append(s);
  q('set', 'autoConfig', false, id);                         // don't let it read buttons and form fields by itself
  q('init', id);
}

export function pixel(name, props, id = PIXEL_ID) {
  const event = metaEvent(name, props);
  if (!id || !event || sent.has(event)) return;
  try { load(id); window.fbq('track', event); sent.add(event); } catch { /* counting never breaks the page */ }
}
