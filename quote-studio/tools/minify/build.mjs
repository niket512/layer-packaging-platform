// Writes the minified copies the pages load (web/*/app.min.js, web/*/app.min.css and the shared stylesheets) from their
// sources. The sources stay the ones people edit; run `npm run build` after any change to them, then commit both.
// A script is bundled with the modules it imports, so each page loads one file. Its identifiers keep their names.
import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import * as esbuild from 'esbuild';
import CleanCSS from 'clean-css';

const web = fileURLToPath(new URL('../../web/', import.meta.url));

const styles = [
  ['shared/makers.css', 'shared/makers.min.css'],
  ['find/app.css', 'find/app.min.css'],
  ['manufacturers/app.css', 'manufacturers/app.min.css'],
];
const scripts = [
  ['directory/app.js', 'directory/app.min.js'],
  ['manufacturers/app.js', 'manufacturers/app.min.js'],
];

// the sources import each other by site address ('/find/model.js'): those resolve inside web/
const siteRoot = {
  name: 'site-root',
  setup(build) {
    build.onResolve({ filter: /^\// }, args =>
      args.path.startsWith(web) ? undefined : { path: join(web, args.path) });   // an entry already has its full path
  },
};

for (const [src, dst] of styles) {
  const text = await readFile(join(web, src), 'utf8');
  const r = new CleanCSS({ level: 2 }).minify(text);
  if (r.errors.length) throw new Error(`${src}: ${r.errors.join('; ')}`);
  await writeFile(join(web, dst), r.styles + '\n');
  console.log(`${dst}: ${text.length} -> ${r.styles.length} bytes`);
}

for (const [src, dst] of scripts) {
  const result = await esbuild.build({
    entryPoints: [join(web, src)],
    bundle: true,
    write: false,
    format: 'esm',
    target: 'es2022',
    minifyWhitespace: true,
    minifySyntax: true,
    minifyIdentifiers: false,
    plugins: [siteRoot],
  });
  const out = result.outputFiles[0].text;
  const text = await readFile(join(web, src), 'utf8');
  await writeFile(join(web, dst), out);
  console.log(`${dst}: ${text.length} -> ${out.length} bytes (bundled with its imports)`);
}
