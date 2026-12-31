/* The files of a project (a design, a picture, a PDF): kept on this device, in IndexedDB, because a project is saved
   here and a browser's small storage would not take a design. A project holds at most 4 files of 18 MB each, the
   same limits the WhatsApp link takes. */
export const MAX_FILES = 4, MAX_FILE = 18e6;
const DB = 'snaplogo-projects', STORE = 'files';
let opened = null;

const open = () => opened ||= new Promise((ok, no) => {
  const r = indexedDB.open(DB, 1);
  r.onupgradeneeded = () => r.result.createObjectStore(STORE);
  r.onsuccess = () => ok(r.result);
  r.onerror = () => no(r.error);
});

async function run(mode, fn) {
  const db = await open();
  return new Promise((ok, no) => {
    const t = db.transaction(STORE, mode);
    const req = fn(t.objectStore(STORE));
    t.oncomplete = () => ok(req.result);
    t.onerror = () => no(t.error);
    t.onabort = () => no(t.error);
  });
}

/* the project's files as File objects; [] when there are none or storage is blocked */
export const getFiles = id => run('readonly', s => s.get(id)).then(v => v || []).catch(() => []);
export const setFiles = (id, files) => run('readwrite', s => s.put(files, id));
export const removeFiles = id => run('readwrite', s => s.delete(id)).catch(() => {});

/* the first problem with adding these files to those already held, or '' when they fit */
export function fitProblem(have, add) {
  const all = [...have, ...add];
  if (all.length > MAX_FILES) return `Up to ${MAX_FILES} files for a project`;
  if (add.some(f => f.size > MAX_FILE)) return 'Files up to 18 MB each';
  return '';
}
