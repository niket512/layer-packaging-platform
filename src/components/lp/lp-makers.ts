import directory from "@/data/manufacturer-network.json";

export type LpMaker = { name: string; city: string; area: string; summary: string; tags: string[]; moq: string; website: string; initials: string };

const TAGS: [RegExp, string][] = [
  [/corrugat/i, "Corrugated"], [/carton|mono/i, "Cartons"], [/mailer|e-?commerce/i, "Mailer boxes"], [/rigid/i, "Rigid boxes"],
  [/print|offset|flexo/i, "Printing"], [/design/i, "Design help"], [/duplex|folding/i, "Folding cartons"], [/gift|premium|luxury/i, "Gift / premium"],
];
const LOCALITY = /(whitefield|indiranagar|jigani|sakinaka|peenya|bommasandra|jigani|electronic city|hosur road|yeshwanthpur|bhiwandi|vasai|andheri|thane|navi mumbai|turbhe|mahape|kandivali|goregaon|lower parel|taloja|rabale|vikhroli|bhandup|kurla|malad)/i;

/** Directory-only facts: tags come from the listed capabilities, MOQ only when the listing states one. */
export function lpMakers(): LpMaker[] {
  return directory.filter(m => /bengaluru|bangalore|mumbai/i.test(m.city)).map(m => {
    const text = `${m.products_and_capabilities} ${m.notes}`;
    const moqNote = m.moq_or_packaging_notes.split(";").find(part => /moq|as few as/i.test(part) && !/no moq stated|moq not stated/i.test(part))?.trim() ?? "";
    const first = (m.products_and_capabilities.split(/;|\. /)[0] ?? "");
    const summary = (first.length > 110 ? `${first.slice(0, first.lastIndexOf(",", 110))}…` : first).replace(/^(a |an )?(bangalore|bengaluru|mumbai)[- ]based /i, "").trim();
    return {
      name: m.company_name, city: /bengaluru|bangalore/i.test(m.city) ? "Bangalore" : "Mumbai",
      area: (m.address.match(LOCALITY)?.[1] ?? "").replace(/\b\w/g, c => c.toUpperCase()),
      summary: summary.charAt(0).toUpperCase() + summary.slice(1),
      tags: TAGS.filter(([re]) => re.test(text)).map(([, t]) => t).slice(0, 3),
      moq: moqNote.length > 70 ? `${moqNote.slice(0, moqNote.lastIndexOf(",", 70) > 0 ? moqNote.lastIndexOf(",", 70) : 70)}…` : moqNote, website: m.website,
      initials: m.company_name.split(/\s+/).filter(w => /^[A-Z]/.test(w)).slice(0, 2).map(w => w[0]).join(""),
    };
  });
}
