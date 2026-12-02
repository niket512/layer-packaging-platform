import { i as design_ship_kraft_default, n as design_mailer_white_default, r as design_printed_kraft_default, t as design_diecut_open_default } from "./design-diecut-open-_P4BWT3V.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/packaging-catalogue-D9AoQApQ.js
var DESIGN_SPECS = [
	{
		id: "kraft-ship",
		name: "Regular slotted carton (RSC)",
		categories: ["shipping"],
		style: "RSC",
		printing: "Plain",
		material: "Kraft",
		useCase: "Shipping",
		description: "Everyday e-commerce dispatch and product protection."
	},
	{
		id: "die-cut",
		name: "Die-cut carry box",
		categories: ["die-cut", "product"],
		style: "Die-cut",
		printing: "Plain",
		material: "White-top",
		useCase: "Product packaging",
		description: "A carry-handle format for retail products and takeaway packs."
	},
	{
		id: "logo-mailer",
		name: "White logo mailer",
		categories: [
			"mailer",
			"printed",
			"product"
		],
		style: "Mailer",
		printing: "1-colour",
		material: "White-top",
		useCase: "Product packaging",
		description: "A clean branded presentation for direct-to-consumer orders."
	},
	{
		id: "pattern-mailer",
		name: "Pattern printed mailer",
		categories: ["mailer", "printed"],
		style: "Mailer",
		printing: "Multicolour",
		material: "White-top",
		useCase: "Gifting",
		description: "All-over artwork for gifting and memorable unboxing."
	},
	{
		id: "brand-shipper",
		name: "Branded kraft shipper",
		categories: ["shipping", "printed"],
		style: "RSC",
		printing: "Multicolour",
		material: "Kraft",
		useCase: "Shipping",
		description: "A shipping carton with colourful brand artwork."
	},
	{
		id: "premium-mailer",
		name: "Premium black mailer",
		categories: [
			"mailer",
			"printed",
			"product"
		],
		style: "Mailer",
		printing: "Foil logo",
		material: "To be confirmed",
		useCase: "Gifting",
		description: "A dark presentation box with a metallic logo reference."
	}
];
var design_mailer_teal_default = "/assets/design-mailer-teal-_sTrMvdN.webp";
var design_mailer_black_default = "/assets/design-mailer-black-DgVy4QlD.webp";
var CLEAR_FILTERS = {
	style: "all",
	printing: "all",
	material: "all",
	useCase: "all",
	features: "all",
	finish: "all",
	quantity: "all"
};
var FAMILIES = [{
	id: "boxes",
	label: "Corrugated Boxes"
}, {
	id: "pouches",
	label: "Flexible Pouches"
}];
var CATEGORIES = {
	boxes: [
		{
			id: "all",
			label: "All Boxes"
		},
		{
			id: "shipping",
			label: "Shipping Boxes"
		},
		{
			id: "mailer",
			label: "E-commerce Mailers"
		},
		{
			id: "product",
			label: "Product Boxes"
		},
		{
			id: "die-cut",
			label: "Die-cut Boxes"
		},
		{
			id: "subscription",
			label: "Subscription Boxes"
		},
		{
			id: "gift",
			label: "Gift Boxes"
		},
		{
			id: "printed",
			label: "Printed Boxes"
		},
		{
			id: "food",
			label: "Food & Beverage"
		},
		{
			id: "specialty",
			label: "Specialty Boxes"
		}
	],
	pouches: [
		{
			id: "all",
			label: "All Pouches"
		},
		{
			id: "stand-up",
			label: "Stand-up Pouches"
		},
		{
			id: "flat",
			label: "Flat Pouches"
		},
		{
			id: "pillow",
			label: "Pillow Pouches"
		},
		{
			id: "flat-bottom",
			label: "Flat-bottom Pouches"
		},
		{
			id: "spout",
			label: "Spout Pouches"
		},
		{
			id: "sachet-stick",
			label: "Sachets & Stick Packs"
		},
		{
			id: "barrier",
			label: "Barrier Pouches"
		}
	]
};
var PRIMARY_FILTERS = {
	boxes: [{
		key: "style",
		label: "Box style",
		options: [
			"Regular Slotted Carton (RSC)",
			"Die-cut",
			"Mailer",
			"Telescope",
			"Other"
		]
	}, {
		key: "printing",
		label: "Printing",
		options: [
			"Plain",
			"One-colour",
			"Logo printed",
			"Multicolour"
		]
	}],
	pouches: [{
		key: "style",
		label: "Pouch type",
		options: [
			"Stand-up",
			"Flat",
			"Pillow",
			"Flat-bottom",
			"Spout",
			"Sachet",
			"Stick Pack"
		]
	}, {
		key: "useCase",
		label: "Application",
		options: [
			"Food & Snacks",
			"Coffee & Tea",
			"Cosmetics",
			"Personal Care",
			"Supplements",
			"Pet Products",
			"Other"
		]
	}]
};
var BOX_IMAGES = {
	"kraft-ship": design_ship_kraft_default,
	"die-cut": design_diecut_open_default,
	"logo-mailer": design_mailer_white_default,
	"pattern-mailer": design_mailer_teal_default,
	"brand-shipper": design_printed_kraft_default,
	"premium-mailer": design_mailer_black_default
};
var BOX_DESIGNS = DESIGN_SPECS.map((d) => ({
	id: d.id,
	name: d.name,
	family: "boxes",
	categories: [
		...d.categories,
		...d.style === "Mailer" ? ["subscription"] : [],
		...d.useCase === "Gifting" ? ["gift"] : []
	],
	image: BOX_IMAGES[d.id] ?? "",
	description: d.description,
	illustrative: true,
	attributes: {
		style: [d.style === "RSC" ? "Regular Slotted Carton (RSC)" : d.style],
		printing: [d.printing === "1-colour" ? "One-colour" : d.printing === "Foil logo" ? "One-colour" : d.printing],
		useCase: d.style === "Mailer" ? [
			"E-commerce",
			"Subscription",
			...d.useCase === "Gifting" ? ["Gifting"] : ["Retail"]
		] : d.style === "RSC" ? ["Shipping", "E-commerce"] : ["Retail"]
	}
}));
function browseDesigns(designs, family, category, filters, search, sort) {
	const terms = search.toLocaleLowerCase().trim().split(/\s+/).filter(Boolean);
	const result = designs.filter((d) => d.family === family && (category === "all" || d.categories.includes(category)) && Object.keys(filters).every((key) => filters[key] === "all" || (filters[key] === "unspecified" ? !d.attributes[key]?.length : d.attributes[key]?.includes(filters[key]))) && terms.every((term) => [
		d.name,
		d.family === "boxes" ? "corrugated boxes" : "flexible pouches",
		d.description,
		...d.categories,
		...Object.values(d.attributes).flat()
	].join(" ").toLocaleLowerCase().includes(term)));
	return sort === "az" ? result.sort((a, b) => a.name.localeCompare(b.name)) : result;
}
function selectedDesignRequirement(designs) {
	return `Please source ${[...new Set(designs.map((d) => FAMILIES.find((f) => f.id === d.family)?.label.toLowerCase()))].join(" and ")} using these design references:\n` + designs.map((d) => `${d.name} [${d.id}]${Object.entries(d.attributes).length ? ` — ${Object.values(d.attributes).flat().join(", ")}` : ""}`).join("\n") + "\nPlease confirm suitability and quotation details with me.";
}
//#endregion
export { PRIMARY_FILTERS as a, FAMILIES as i, CATEGORIES as n, browseDesigns as o, CLEAR_FILTERS as r, selectedDesignRequirement as s, BOX_DESIGNS as t };
