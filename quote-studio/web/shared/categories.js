/* The packaging categories and the maker types in each: one list (categories.json) that the manufacturers page, the
   project page and the WhatsApp sheet all read. To add a category, add an entry to categories.json; its maker types
   appear as filters once makers carry them. */
let loaded = null;
export function categories() {
  loaded ??= fetch('/shared/categories.json').then(r => r.json()).then(d => d.categories || []).catch(() => []);
  return loaded;
}
/* the first category that covers any of a maker's types; 'other' when none does */
export const categoryOf = (m, list) =>
  list.find(c => c.types.some(t => Object.prototype.hasOwnProperty.call(m.types || {}, t.key))) || list.find(c => c.key === 'other') || null;
