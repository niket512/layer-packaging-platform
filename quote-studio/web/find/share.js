// The page a maker opens from the WhatsApp message (/find/r/<token>, backend/find_share.py). WhatsApp's link carries
// only text, so their files are uploaded for that page to show: when they tap WhatsApp, never before.
import { readImage, readVideo } from '/shared/util.js';
import { shareBox, shareFile } from './model.js';

const PHOTO = /\.(png|jpe?g|webp|gif)$/i, VIDEO = /\.(mp4|mov|m4v|webm|3gp)$/i;
const MAX_PHOTO = 8e6, MAX_VIDEO = 18e6;
const asDataURL = file => new Promise((ok, no) => {
  const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = () => no(new Error(`Couldn’t open ${file.name}`)); r.readAsDataURL(file);
});

/* their file as it is where the server can take it; a large photo smaller; a long video as four frames */
async function fileFor(file) {
  if (file.type === 'application/pdf' || /\.pdf$/i.test(file.name))
    return { name: /\.pdf$/i.test(file.name) ? file.name : `${file.name}.pdf`, data_url: await asDataURL(file) };
  if (/^video\//.test(file.type) || VIDEO.test(file.name)) {
    if (VIDEO.test(file.name) && file.size <= MAX_VIDEO) return { name: file.name, data_url: await asDataURL(file) };
    return { name: `${file.name} frames.jpg`, data_url: (await readVideo(file, 1280)).data_url, partial: true };
  }
  if (PHOTO.test(file.name) && file.size <= MAX_PHOTO) return { name: file.name, data_url: await asDataURL(file) };
  const { data_url } = await readImage(file, 2400);
  return { name: `${file.name.replace(/\.\w+$/, '')}.${data_url.slice(11, data_url.indexOf(';'))}`, data_url };
}

const made = new Map();                                    // what was shared -> the page that holds it
export const shared = key => made.get(key);
/* {url, sent, missed}: how many of their files the page has whole, and how many they must send in the chat */
export async function share(key, details, files) {
  const { token, url } = await shareBox(details);
  let sent = 0, missed = 0;
  for (const f of files) {
    try {
      const body = await fileFor(f);
      await shareFile(token, body);
      if (body.partial) missed += 1; else sent += 1;
    } catch { missed += 1; }
  }
  const out = { url: new URL(url, location.origin).href, sent, missed };
  made.set(key, out);
  return out;
}
