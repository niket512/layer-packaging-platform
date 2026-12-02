import { _ as sourcingSubmission } from "./sourcing-BsioEI0I.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/sourcing-form-Dq3N81_L.js
var FORM_FORMATS = {
	boxes: [
		"Shipping box",
		"Mailer box",
		"Product box",
		"Die-cut box",
		"Gift box",
		"Not sure, help me choose"
	],
	pouches: [
		"Stand-up pouch",
		"Flat pouch",
		"Flat-bottom pouch",
		"Spout pouch",
		"Sachet / stick pack",
		"Not sure, help me choose"
	]
};
var FORM_STEPS = [
	{
		label: "Packaging",
		topics: ["format"]
	},
	{
		label: "WhatsApp",
		topics: ["phone"]
	},
	{
		label: "Details",
		topics: [
			"quantity",
			"size",
			"printing",
			"material",
			"wall",
			"closure",
			"finishing",
			"delivery",
			"notes"
		]
	}
];
var NOT_SURE_SIZE = "Not sure about dimensions";
var SIZE_SUGGESTIONS = {
	boxes: [
		"Small · 6 × 4 × 2 in",
		"Medium · 10 × 8 × 4 in",
		"Large · 14 × 10 × 6 in",
		NOT_SURE_SIZE
	],
	pouches: [
		"100 g",
		"250 g",
		"500 g",
		"1 kg",
		NOT_SURE_SIZE
	]
};
/** Indian mobile: 10 digits starting 6–9, optionally prefixed by +91, 91 or 0. */
function indianMobile(phone) {
	if (!/^[+\d\s()-]+$/.test(phone.trim())) return null;
	let digits = phone.replace(/\D/g, "");
	if (digits.length === 12 && digits.startsWith("91")) digits = digits.slice(2);
	else if (digits.length === 11 && digits.startsWith("0")) digits = digits.slice(1);
	return /^[6-9]\d{9}$/.test(digits) ? `+91 ${digits}` : null;
}
function applyDesignToForm(family, values, designs, step) {
	const prefill = designFormPrefill(designs);
	if (!prefill) return null;
	const nextValues = {
		...Object.fromEntries(Object.entries(values).filter(([key, value]) => value.trim() && (family === prefill.family || ![
			"format",
			"wall",
			"closure",
			"material"
		].includes(key)))),
		...prefill.values
	};
	const nextStep = nextValues["format"] ? step === 0 ? 1 : Math.min(step, 2) : 0;
	return {
		family: prefill.family,
		values: nextValues,
		step: nextStep
	};
}
function designFormPrefill(designs) {
	const first = designs[0];
	if (!first) return null;
	const sameFamily = designs.filter((d) => d.family === first.family);
	const unique = (key) => [...new Set(sameFamily.flatMap((d) => d.attributes[key] ?? []))];
	const styles = {
		"Regular Slotted Carton (RSC)": "Shipping box",
		Mailer: "Mailer box",
		"Die-cut": "Die-cut box",
		"Stand-up": "Stand-up pouch",
		Flat: "Flat pouch",
		"Flat-bottom": "Flat-bottom pouch",
		Spout: "Spout pouch",
		Sachet: "Sachet / stick pack",
		"Stick Pack": "Sachet / stick pack"
	};
	const values = {};
	const style = unique("style");
	const styleLabel = style.length === 1 && style[0] ? styles[style[0]] : void 0;
	if (styleLabel) values["format"] = styleLabel;
	const printing = unique("printing");
	const printLabel = printing.length === 1 && printing[0] ? {
		Plain: "Plain",
		"Logo printed": "Logo only",
		Multicolour: "Multicolour"
	}[printing[0]] : void 0;
	if (printLabel) values["printing"] = printLabel;
	const closures = unique("features").filter((feature) => [
		"Zipper",
		"Spout",
		"Heat seal"
	].includes(feature));
	if (first.family === "pouches" && closures.length === 1 && closures[0]) values["closure"] = closures[0];
	return {
		family: first.family,
		values
	};
}
function formBrief(family, values) {
	return Object.entries({
		...values,
		format: `${family === "boxes" ? "Boxes" : "Flexible pouches"}${values["format"] ? ` — ${values["format"]}` : ""}`
	}).filter(([, value]) => value.trim()).map(([topic, value]) => ({
		topic,
		value: value.trim(),
		source: "buyer"
	}));
}
function formSubmission(brief, phone, notes, images) {
	return sourcingSubmission([{
		query: ["Guided packaging request", notes.trim()].filter(Boolean).join("\n"),
		matches: [],
		images
	}], phone, void 0, brief);
}
//#endregion
export { designFormPrefill as a, indianMobile as c, applyDesignToForm as i, FORM_STEPS as n, formBrief as o, SIZE_SUGGESTIONS as r, formSubmission as s, FORM_FORMATS as t };
