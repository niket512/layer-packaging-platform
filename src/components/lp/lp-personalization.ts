import { LP_BOXES, type LpBox } from "./lp-model";

const BOX_TERMS: { box: LpBox; pattern: RegExp }[] = [
  { box: "mailer", pattern: /\bmailers?\b/i },
  { box: "corrugated", pattern: /\b(corrugated|shipping|courier|brown|cardboard)\b/i },
  { box: "carton", pattern: /\b(cartons?|product|mono|folding|retail)\b/i },
  { box: "rigid", pattern: /\b(rigid|luxury|premium|hard)\b/i },
  { box: "gift", pattern: /\b(gifts?|hampers?)\b/i },
  { box: "display", pattern: /\b(display|counter)\b/i },
];
// Only cities with makers shown on the page; other cities would promise a list we do not have.
const CITIES = [
  { name: "Bangalore", pattern: /\b(bangalore|bengaluru)\b/i },
  { name: "Mumbai", pattern: /\bmumbai\b/i },
];
const NOUN: Record<string, string> = { mailer: "mailer box", corrugated: "corrugated box", carton: "carton box", rigid: "rigid box", gift: "gift box", display: "display box" };

export function lpSearchIntent(search: string) {
  const params = new URLSearchParams(search);
  const query = ["kw", "utm_term", "q", "query"].map(key => params.get(key) ?? "").join(" ").slice(0, 1000);
  const explicit = LP_BOXES.find(box => box.id === params.get("bt"));
  const box: LpBox | "" = explicit?.id ?? BOX_TERMS.find(term => term.pattern.test(query))?.box ?? "";
  const city = CITIES.find(item => item.pattern.test(params.get("city") ?? ""))?.name ?? CITIES.find(item => item.pattern.test(query))?.name ?? "";
  const title = (box && NOUN[box]) || "box";
  return { box, city, noun: title, heading: `Compare quotes from top ${title} manufacturers${city ? ` in ${city}` : ""}` };
}
/** Tab and share text for an LP, from the bt box param only. */
export function lpMetaText(bt: unknown) {
  const noun = typeof bt === "string" && bt in NOUN ? NOUN[bt]! : "box";
  const title = noun === "box" ? "Compare Quotes from Top Box Manufacturers | Snaplogo" : `${noun.replace(/\b\w/g, c => c.toUpperCase())} Quotes from Top Manufacturers | Snaplogo`;
  return { title, description: `Compare quotes from top ${noun} manufacturers on WhatsApp. First quotes in 6 hours. No middlemen, no commission.` };
}
