export type LpMaker = { name: string; city: string; area: string; summary: string };

/** Four directory listings (src/data/manufacturer-network.json), copied here so the landing page does not ship the whole directory. Directory facts only. */
export const LP_MAKERS: LpMaker[] = [
  {
    "name": "Akshay Packaging Industries",
    "city": "Bangalore",
    "area": "Whitefield",
    "summary": "Customized carton manufacturing across primary, secondary, bulk and other packaging categories"
  },
  {
    "name": "Astra Pack",
    "city": "Bangalore",
    "area": "",
    "summary": "Packaging company offering corrugated boxes, sheets, rolls and partitions\u2026"
  },
  {
    "name": "Keval Pack",
    "city": "Mumbai",
    "area": "Goregaon",
    "summary": "5-ply corrugated packaging boxes, corrugated cartons, packaging and carton boxes, cardboard food-packing boxes\u2026"
  },
  {
    "name": "Integrated Packaging Solution",
    "city": "Mumbai",
    "area": "Sakinaka",
    "summary": "3-ply, 5-ply and 7-ply corrugated boxes"
  }
];
