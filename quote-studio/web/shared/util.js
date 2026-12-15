// Small DOM and formatting helpers shared by the brand studio, factory workspace and console.

export function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'class') n.className = v;
    else if (k === 'html') n.innerHTML = v;
    else if (k.startsWith('on') && typeof v === 'function') n.addEventListener(k.slice(2), v);
    else if (k === 'style' && typeof v === 'object') Object.assign(n.style, v);
    else n.setAttribute(k, v === true ? '' : v);
  }
  for (const c of kids.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    n.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return n;
}

const SVGNS = 'http://www.w3.org/2000/svg';
export function svg(tag, attrs = {}, ...kids) {
  const n = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'href') n.setAttributeNS('http://www.w3.org/1999/xlink', 'href', v);
    n.setAttribute(k, v);
  }
  for (const c of kids.flat(Infinity)) if (c) n.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return n;
}

export const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

// escape, then **bold** and line breaks
export const md = s => esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\n/g, '<br>');

export function inr(n, dp) {
  if (n === null || n === undefined || isNaN(n)) return '–';
  const d = dp ?? (Math.abs(n) < 100 ? 2 : 0);
  return '₹' + Number(n).toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d });
}
export const num = n => (n === null || n === undefined) ? '–' : Number(n).toLocaleString('en-IN');

export function ago(ts) {
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 60) return 'just now';
  if (s < 3600) return Math.floor(s / 60) + ' min ago';
  if (s < 86400) return Math.floor(s / 3600) + ' h ago';
  return Math.floor(s / 86400) + ' d ago';
}

export function debounce(fn, ms = 300) {
  let t;
  return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}

export const dims = (d, unit = 'mm') => d ? d.map(x => Math.round(x)).join(' × ') + ' ' + unit : '–';

export function store(key, value) {
  try {
    if (value === undefined) return JSON.parse(localStorage.getItem(key) || 'null');
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, JSON.stringify(value));
  } catch { return null; }
}

// Resize an image file in the browser: max 1600 px, JPEG 0.85 (PNG kept for logos with transparency)
export function readImage(file, max = 1600) {
  return new Promise((resolve, reject) => {
    if (!/^image\/(png|jpe?g|webp|gif|svg\+xml)$/.test(file.type)) return reject(new Error('Use a PNG, JPG, WebP or SVG image'));
    if (file.size > 15 * 1024 * 1024) return reject(new Error('Image is larger than 15 MB'));
    const fr = new FileReader();
    fr.onerror = () => reject(new Error('Could not read the image'));
    fr.onload = () => {
      const img = new Image();
      img.onerror = () => reject(new Error('Could not open the image'));
      img.onload = () => {
        const svgIn = file.type === 'image/svg+xml';    // an SVG is drawn to a PNG: never stored or served as SVG
        const w = img.width || max, h = img.height || max;     // an SVG without a size: drawn at the largest side
        const k = svgIn ? max / Math.max(w, h) : Math.min(1, max / Math.max(w, h));
        if (file.type === 'image/png' && k === 1 && file.size < 2.5e6) return resolve({ data_url: fr.result, name: file.name });
        const c = document.createElement('canvas');
        c.width = Math.round(w * k); c.height = Math.round(h * k);
        const g = c.getContext('2d');
        const png = file.type === 'image/png' || svgIn;
        if (!png) { g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); }
        g.drawImage(img, 0, 0, c.width, c.height);
        resolve({ data_url: png ? c.toDataURL('image/png') : c.toDataURL('image/jpeg', 0.85), name: file.name });
      };
      img.src = fr.result;
    };
    fr.readAsDataURL(file);
  });
}

// A video, read in the browser (it is never uploaded): four frames spread over it, in time order, drawn as one
// 2 x 2 JPEG so the photo reader sees the item or box from several angles in one picture (founder, 12 Dec 2026).
export const VIDEO_FRAMES = 4;
export function readVideo(file, max = 1280) {
  return new Promise((resolve, reject) => {
    if (!/^video\//.test(file.type) && !/\.(mp4|mov|m4v|webm|3gp)$/i.test(file.name)) return reject(new Error('Use an MP4, MOV or WebM video'));
    if (file.size > 500 * 1024 * 1024) return reject(new Error('Video is larger than 500 MB'));
    const url = URL.createObjectURL(file), v = document.createElement('video');
    let done = false;
    const end = (err, out) => { if (done) return; done = true; clearTimeout(t); v.removeAttribute('src'); v.load(); URL.revokeObjectURL(url); err ? reject(err) : resolve(out); };
    const t = setTimeout(() => end(new Error("Couldn't read that video. Send a photo or a screenshot instead.")), 20000);
    const seek = s => new Promise((ok, no) => {
      const on = () => { v.removeEventListener('seeked', on); ok(); };
      v.addEventListener('seeked', on);
      try { v.currentTime = s; } catch (e) { no(e); }
    });
    v.muted = true; v.playsInline = true; v.preload = 'auto';
    v.setAttribute('playsinline', ''); v.setAttribute('muted', '');
    v.onerror = () => end(new Error("Couldn't open that video here. Send a photo or a screenshot instead."));
    v.addEventListener('loadeddata', async () => {
      try {
        const vw = v.videoWidth, vh = v.videoHeight, dur = isFinite(v.duration) ? v.duration : 0;
        if (!vw || !vh) throw new Error("Couldn't read that video. Send a photo or a screenshot instead.");
        const k = Math.min(1, max / 2 / Math.max(vw, vh)), cw = Math.round(vw * k), ch = Math.round(vh * k);
        const c = document.createElement('canvas');
        c.width = cw * 2; c.height = ch * 2;
        const g = c.getContext('2d');
        g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
        for (let i = 0; i < VIDEO_FRAMES; i++) {
          await seek(dur ? Math.min(dur - 0.05, dur * (0.1 + 0.8 * i / (VIDEO_FRAMES - 1))) : 0);
          g.drawImage(v, (i % 2) * cw, Math.floor(i / 2) * ch, cw, ch);
        }
        end(null, { data_url: c.toDataURL('image/jpeg', 0.82), name: file.name, video: { secs: Math.round(dur), frames: VIDEO_FRAMES } });
      } catch (e) { end(e instanceof Error && e.message ? e : new Error("Couldn't read that video. Send a photo or a screenshot instead.")); }
    }, { once: true });
    v.src = url;
    v.load();
  });
}

// Hover previews only where a real pointer hovers (phones fire mouseenter/focus on tap: research/mobile fix 4)
export const canHover = () => matchMedia('(hover: hover) and (pointer: fine)').matches;
// The phone layout (one column, bottom bar, sheets); 768 px and up is the two-pane layout
export const isPhone = () => matchMedia('(max-width: 767px)').matches;
export const coarse = () => matchMedia('(pointer: coarse)').matches;

// the WhatsApp mark on a Send that opens WhatsApp to the factory (founder, Dec)
export const WA_SVG = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false"><path fill="currentColor" d="M12.04 2C6.58 2 2.13 6.45 2.13 11.91c0 1.75.46 3.45 1.32 4.95L2.05 22l5.25-1.38a9.86 9.86 0 0 0 4.74 1.21c5.46 0 9.91-4.45 9.91-9.91C21.95 6.45 17.5 2 12.04 2Zm5.78 14.1c-.24.68-1.42 1.3-1.95 1.35-.5.05-.97.23-3.27-.68-2.77-1.09-4.52-3.93-4.66-4.11-.13-.18-1.11-1.48-1.11-2.82s.7-2 .95-2.27c.25-.27.54-.34.72-.34l.52.01c.17 0 .39-.06.61.47.24.56.79 1.92.86 2.06.07.14.11.3.02.48-.09.18-.14.3-.27.46-.14.16-.29.36-.41.48-.14.14-.28.29-.12.56.16.27.71 1.17 1.53 1.9 1.05.94 1.94 1.23 2.21 1.37.27.14.43.11.59-.07.16-.18.68-.79.86-1.07.18-.27.36-.23.61-.14.25.09 1.59.75 1.86.89.27.14.45.2.52.32.07.11.07.66-.17 1.34Z"/></svg>';

// the unit the brand sizes in: the one they typed ("20 x 15 x 10 cm", "सेमी") or picked; inches until they say (QA 20)
const UNIT_KEY = 'snaplogo.unit', UNIT_MM = { in: 25.4, cm: 10, mm: 1 };
export function unitPref() { try { return UNIT_MM[sessionStorage.getItem(UNIT_KEY)] ? sessionStorage.getItem(UNIT_KEY) : 'in'; } catch { return 'in'; } }
export function setUnitPref(u) { if (UNIT_MM[u]) try { sessionStorage.setItem(UNIT_KEY, u); } catch { /* private mode */ } }
export function unitFromText(t) {
  const s = String(t || '').toLowerCase();
  if (/\d\s*(cm|cms|centimet|सेमी|से\.?\s?मी)/.test(s)) return 'cm';
  if (/\d\s*(mm|millimet|मिमी|मि\.?\s?मी)/.test(s)) return 'mm';
  if (/\d\s*(in\b|inch|inches|"|इंच)/.test(s)) return 'in';
  return null;
}
// UNITS_MATRIX (16 Dec): sizes are priced in exact mm; the screen shows a size exactly as it was typed (U3), else inches to
// 2 decimals, cm and mm to 1, trailing zeros dropped (U4). setTypedSource: where the page keeps the typed sizes ({key: {values, unit}}).
let typedSrc = () => null;
export const setTypedSource = fn => { typedSrc = fn; };
const numTxt = (x, dp) => String(+Number(x).toFixed(dp));
export const typedFor = (d, u, typed = typedSrc()) => Object.values(typed || {}).find(t => t && t.unit === u && (t.values || []).length === 3
  && d && t.values.every((v, i) => Math.abs(v * UNIT_MM[u] - d[i]) < 1e-3)) || null;
export const sizeText = (d, u = unitPref()) => {
  const t = typedFor(d, u);
  return (t ? t.values.map(v => numTxt(v, 3)) : d.map(x => numTxt(x / UNIT_MM[u], u === 'in' ? 2 : 1))).join(' × ') + ' ' + u;
};
// a length whose trade norm is mm (board thickness, caliper, turn-in, trims): "3 mm (0.12 in)" (U5)
export const mmIn = mm => `${numTxt(mm, 1)} mm (${numTxt(mm / 25.4, 2)} in)`;

// The unit the drawings (3D, dieline, rigid parts) label sizes in: inches for brands (founder, Dec); the factory
// workspace sets mm, or follows its Quote a job mm / in toggle (QA factory 13: one unit on one screen).
export const DRAW = { unit: 'in' };
export const lenNum = mm => (DRAW.unit === 'mm' ? numTxt(mm, 1) : numTxt(mm / 25.4, 2));      // U4: display only
export const lenUnit = () => (DRAW.unit === 'mm' ? 'mm' : 'in');
