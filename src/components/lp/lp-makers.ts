export type LpMaker = { name: string; city: string; area: string; summary: string; tags: string[]; website: string };

/** Ten directory listings (src/data/manufacturer-network.json), copied here so the landing page does not ship the whole directory. Directory facts only. */
export const LP_MAKERS: LpMaker[] = [
  { name: "Akshay Packaging Industries", city: "Bangalore", area: "Whitefield", summary: "Customised cartons for primary, secondary and bulk packaging.", tags: ["Cartons", "Custom"], website: "https://www.akshaypackaging.com/" },
  { name: "Integrated Packaging Solution", city: "Mumbai", area: "Sakinaka", summary: "3, 5 and 7-ply corrugated boxes; flexo, litho and offset printed boxes and mailers.", tags: ["Mailers", "Printed", "Corrugated"], website: "https://www.integratedpackagingsolution.co.in/" },
  { name: "Marudhar Packaging", city: "Bangalore", area: "Peenya", summary: "Corrugated, gift, printed and laminated boxes, plus partitions.", tags: ["Gift", "Printed", "Corrugated"], website: "https://www.marudharpackaging.com/" },
  { name: "Keval Pack", city: "Mumbai", area: "Goregaon", summary: "5-ply corrugated boxes, food-packing boxes, printed duplex cartons and gift boxes.", tags: ["Cartons", "Gift", "Food"], website: "https://www.kevalpack.in/" },
  { name: "Box Makers India", city: "Bangalore", area: "JP Nagar", summary: "300+ types of corrugated carton boxes, including universal and self-lock boxes.", tags: ["Corrugated", "Mailers"], website: "https://boxmakersindia.com/" },
  { name: "S. B. Packs & Prints", city: "Mumbai", area: "", summary: "Export cartons, heavy-duty 7-ply and printed corrugated boxes.", tags: ["Export", "Printed"], website: "https://www.sbpacksandprint.com/" },
  { name: "Multi Packaging Industry", city: "Bangalore", area: "Bommasandra", summary: "Tray-type boxes, printed PDQ trays and colour flexo printed boxes.", tags: ["Display", "Printed"], website: "https://multipackaging.in/" },
  { name: "National Packaging Company", city: "Bangalore", area: "", summary: "Corrugated, board, E-flute and wax-coated boxes; small, fast-turnaround runs.", tags: ["Corrugated", "E-flute"], website: "https://www.nationalpackaging.co.in/" },
  { name: "Astra Pack", city: "Bangalore", area: "", summary: "Corrugated boxes, sheets, rolls and partitions, plus package design.", tags: ["Corrugated", "Design"], website: "https://www.astrapack.in/" },
  { name: "Motto Packaging Industries", city: "Bangalore", area: "Indiranagar", summary: "3 to 9-ply corrugated, export-quality and E-flute printed boxes.", tags: ["Corrugated", "Export"], website: "http://mottopackaging.com/" },
];
