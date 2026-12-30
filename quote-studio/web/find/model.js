/* What the screen needs that isn't markup: Quote Studio's catalogue and recommendations (over the API), and a few
   constants. Designs, boards, the box we recommend and who can make it are the engine's. Dates and replies are
   sample data. The only prices are makers' own instant quotes. */
export const $ = id => document.getElementById(id);
export const fmt = n => Math.round(n).toLocaleString('en-IN');
export const day = n => new Date(Date.now() + n * 864e5).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });
export const cm = d => d.map(v => +(v / 10).toFixed(1)).join(' × ') + ' cm';

/* the same visitor id the tracker keeps (snaplogo.anon), so the AI caps count each visitor, not each shared IP address */
const visitorHeader = () => { try { const v = localStorage.getItem('snaplogo.anon'); return v ? { 'X-Anon-Id': v } : {}; } catch { return {}; } };
async function call(path, body) {
  const r = await fetch(path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json', ...visitorHeader() }, body: JSON.stringify(body) } : { headers: visitorHeader() });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || `The server said ${r.status}`);
  return d;
}
/* real makers can be asked for anything the studio knows; the sample factories only for what they run */
export const loadCatalog = demo => Promise.all([call('/api/catalog'), call('/api/designs'), call(demo ? '/api/find/options' : '/api/find/catalogue')]);
export const recommend = body => call('/api/find/recommend', body);
export const readFiles = (files, text) => call('/api/find/read', text ? { files, text } : { files });   // a message sent with the files goes with them
export const readText = text => call('/api/find/read', { text });
export const quotesFor = body => call('/api/find/quotes', body);
export const rankBrief = body => call('/api/find/retrieve', body);
export const understandText = body => call('/api/find/understand', body);   // {text} → what the words mean for box makers      // {text, ids} → {scores}: how close each maker is to the brief
export const shareBox = body => call('/api/find/share', body);
export const shareFile = (token, file) => call(`/api/find/share/${token}/file`, file);
export const dielineFor = spec => call('/api/dieline', { spec });

/* words that name a box design */
export const DESIGN_WORDS = [[/pizza/, '0462'], [/cake box/, 'CAKE'], [/mithai box|sweet box/, 'MITHAI'], [/pillow/, 'PILLOW'], [/window carton/, 'WINDOW'],
  [/hexagon/, '0730'], [/octagon/, '0476'], [/magnetic|book box/, 'R-BOOK'], [/drawer/, '0509'], [/sleeve/, '0503'], [/lid[ -]and[ -]base|lid[ -]base|telescope|shoe ?box/, '0300'],
  [/tuck[ -]?end/, 'TUCK'], [/shipping box|shipper|rsc\b/, '0201'], [/\btray\b/, '0448'], [/\bmailer/, '0427']];

export const CITIES = ['Mumbai', 'Delhi', 'Bengaluru', 'Pune', 'Chennai', 'Hyderabad'];
const TRANSIT = { Bengaluru: 1, Chennai: 2, Hyderabad: 2, Mumbai: 3, Pune: 3, Delhi: 5 };      // every demo maker is near Bengaluru
export const transit = city => TRANSIT[city] ?? 4;
export const PRINTS = { none: 'No print', logo: 'Logo', full: 'Full colour' };
export const USAGE = { courier: 'By courier', retail: 'On a shelf', gift: 'As a gift', bulk: 'In bulk' };
export const USED = { courier: 'Courier', retail: 'Shelf', gift: 'Gift', bulk: 'Bulk' };     // Quote Studio's words
export const UNITS = { in: 25.4, cm: 10, mm: 1 };
export const EXTRAS = { foil: 'Foil', spot_uv: 'Spot UV', cold_foil: 'Cold foil', emboss: 'Emboss', deboss: 'Deboss', metallic_ink: 'Metallic ink', metallic_paper: 'Metallic paper', raised_uv: 'Raised UV', textured: 'Textured' };
export const FEATURES = { window: 'Window', handle_holes: 'Handle holes', tear_strip: 'Tear strip', vents: 'Air vents' };
export const PRODUCTION = ['Board cut', 'Printed', 'Formed', 'Quality checked', 'Dispatched'];
