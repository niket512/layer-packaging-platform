import { LP_BOXES, type LpBox } from "./lp-model";

const BOX_TERMS: { box: LpBox; pattern: RegExp }[] = [
  { box: "mailer", pattern: /\bmailers?\b/i },
  { box: "corrugated", pattern: /\b(corrugated|shipping|courier|brown|cardboard)\b/i },
  { box: "carton", pattern: /\b(cartons?|product|mono|folding|retail)\b/i },
  { box: "rigid", pattern: /\b(rigid|luxury|premium|hard)\b/i },
  { box: "gift", pattern: /\b(gifts?|hampers?)\b/i },
  { box: "display", pattern: /\b(display|counter)\b/i },
];
const CITIES = [
  { name: "Bangalore", pattern: /\b(bangalore|bengaluru)\b/i },
  { name: "Navi Mumbai", pattern: /\bnavi mumbai\b/i },
  ...["Mumbai", "Thane", "Bhiwandi", "Vasai", "Ahmedabad", "Delhi", "Chennai", "Hyderabad", "Pune", "Jaipur", "Kolkata", "Surat", "Noida", "Gurugram", "Gurgaon"].map(name => ({ name, pattern: new RegExp(`\\b${name}\\b`, "i") })),
];

export function lpSearchIntent(search: string) {
  const params = new URLSearchParams(search);
  const query = ["kw", "utm_term", "q", "query"].map(key => params.get(key) ?? "").join(" ").slice(0, 1000);
  const explicit = LP_BOXES.find(box => box.id === params.get("bt"));
  const box: LpBox | "" = explicit?.id ?? BOX_TERMS.find(term => term.pattern.test(query))?.box ?? "";
  const city = CITIES.find(item => item.pattern.test(params.get("city") ?? ""))?.name ?? CITIES.find(item => item.pattern.test(query))?.name ?? "";
  const title = LP_BOXES.find(item => item.id === box && item.id !== "unsure")?.title.toLowerCase() ?? "custom box";
  return { box, city, heading: `Find trusted ${title} manufacturers${city ? ` in ${city}` : ""}` };
}