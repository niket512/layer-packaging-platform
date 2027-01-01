// Writes the minified copies the directory home loads (web/*.min.css, web/*.min.js) from their sources.
// The sources stay the ones people edit; run `npm run build` after any change to them, then commit both.
import { readFile, writeFile } from 'node:fs/promises';
import { minify as terser } from 'terser';
import CleanCSS from 'clean-css';

const web = new URL('../../web/', import.meta.url);
const pairs = [
  ['shared/makers.css', 'shared/makers.min.css', 'css'],
  ['find/app.css', 'find/app.min.css', 'css'],
  ['directory/app.js', 'directory/app.min.js', 'js'],
];

for (const [src, dst, kind] of pairs) {
  const text = await readFile(new URL(src, web), 'utf8');
  let out;
  if (kind === 'css') {
    const r = new CleanCSS({ level: 2 }).minify(text);
    if (r.errors.length) throw new Error(`${src}: ${r.errors.join('; ')}`);
    out = r.styles;
  } else {
    // names are kept (mangle off): the script's top-level functions and ids stay readable in errors
    const r = await terser(text, { module: true, compress: true, mangle: false });
    if (r.error) throw r.error;
    out = r.code;
  }
  await writeFile(new URL(dst, web), out + '\n');
  console.log(`${dst}: ${text.length} -> ${out.length} bytes`);
}
