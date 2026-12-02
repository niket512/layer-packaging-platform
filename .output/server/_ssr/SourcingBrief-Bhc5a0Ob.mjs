import { i as __toESM } from "../_runtime.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Input } from "./input-DZABqqwC.mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { K as FileText, s as TriangleAlert, st as Check, t as X, x as Pencil } from "../_libs/lucide-react.mjs";
import { m as sortSourcingBrief, t as BRIEF_LABELS, v as unclearBriefNotes } from "./sourcing-BsioEI0I.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/SourcingBrief-Bhc5a0Ob.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
var SOURCING_LEAD_EVENT = "sourcing_lead_submitted";
/** Emits a tag-manager-ready signal, not a Google Ads conversion by itself. */
function createSourcingLeadTracker(emit) {
	const recorded = /* @__PURE__ */ new Set();
	return (leadId, saved) => {
		if (!saved || !leadId || recorded.has(leadId)) return false;
		recorded.add(leadId);
		emit({
			event: SOURCING_LEAD_EVENT,
			lead_id: leadId
		});
		return true;
	};
}
var recordSourcingLead = createSourcingLeadTracker((event) => {
	const target = window;
	target.dataLayer = target.dataLayer ?? [];
	target.dataLayer.push(event);
});
var PENDING = "snaplogo.conversion.pending";
var FIRED = "snaplogo.conversion.fired";
/** Called right after an enquiry is saved; the thank-you page fires conversions only for this pending ID. */
function markConversionPending(leadId, storage = localStorage) {
	try {
		storage.setItem(PENDING, leadId);
	} catch {}
}
/** Returns true once per saved enquiry; refreshes and revisits of the thank-you page return false. */
function consumeConversion(leadId, storage = localStorage) {
	if (!leadId) return false;
	try {
		const fired = JSON.parse(storage.getItem(FIRED) ?? "[]");
		const pending = storage.getItem(PENDING);
		storage.removeItem(PENDING);
		if (pending !== leadId || fired.includes(leadId)) return false;
		storage.setItem(FIRED, JSON.stringify([...fired, leadId].slice(-50)));
		return true;
	} catch {
		return false;
	}
}
function SourcingBrief({ fields, submitted, disabled, onSave }) {
	const [editing, setEditing] = (0, import_react.useState)(false);
	const [draft, setDraft] = (0, import_react.useState)([]);
	if (!fields.length) return null;
	const ordered = sortSourcingBrief(fields);
	const notes = unclearBriefNotes(ordered);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		"aria-label": "Your packaging brief",
		className: submitted ? "mt-6 border-t border-border pt-4" : "my-6 border-y border-border py-4",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "mb-1.5 flex items-center justify-between gap-3",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("h2", {
					className: "flex items-center gap-2 text-sm font-semibold",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(FileText, { className: "h-3.5 w-3.5 text-primary" }), "Your packaging brief"]
				}), !!onSave && !disabled && !editing && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
					variant: "ghost",
					size: "sm",
					className: "h-7 px-2 text-xs text-primary hover:text-primary",
					onClick: () => {
						setDraft(ordered);
						setEditing(true);
					},
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Pencil, { className: "h-3 w-3" }), "Edit brief"]
				})]
			}),
			editing ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "space-y-2",
				children: draft.map((field, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "flex flex-row items-center gap-3",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
						htmlFor: `brief-${field.topic}`,
						className: "w-28 shrink-0 text-[11px] font-medium uppercase tracking-wide text-muted-foreground sm:w-36",
						children: BRIEF_LABELS[field.topic]
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
						id: `brief-${field.topic}`,
						className: "h-8 flex-1 text-[13px]",
						value: field.value,
						maxLength: 240,
						onChange: (e) => setDraft((prev) => prev.map((f, j) => i === j ? {
							...f,
							value: e.target.value,
							source: "buyer"
						} : f))
					})]
				}, field.topic))
			}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dl", {
				className: "divide-y divide-border/50",
				children: ordered.map((field) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "flex flex-row items-baseline gap-3 py-0.5 first:pt-0 last:pb-0",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
						className: "w-28 shrink-0 text-[11px] font-medium uppercase tracking-wide text-muted-foreground sm:w-36",
						children: BRIEF_LABELS[field.topic]
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("dd", {
						className: "min-w-0 flex-1",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
							className: "break-words text-[13px] font-medium leading-snug",
							children: [field.value, field.source === "image" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								className: "ml-1.5 text-[11px] font-normal text-muted-foreground",
								children: "From design"
							})]
						}), notes[field.topic] && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
							className: "ml-2 inline-flex translate-y-px items-center gap-1 rounded bg-[hsl(var(--sourcing-warning-soft))] px-1.5 py-0.5 text-[11px] font-medium text-[hsl(var(--sourcing-warning))]",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TriangleAlert, {
								className: "h-2.5 w-2.5 shrink-0",
								"aria-hidden": true
							}), notes[field.topic]]
						})]
					})]
				}, field.topic))
			}),
			editing && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "mt-3 flex justify-end gap-2",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
					variant: "ghost",
					size: "sm",
					className: "h-8",
					onClick: () => setEditing(false),
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(X, {}), "Cancel"]
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
					size: "sm",
					className: "h-8",
					onClick: () => {
						onSave?.(draft);
						setEditing(false);
					},
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, {}), "Save details"]
				})]
			})
		]
	});
}
//#endregion
export { recordSourcingLead as i, consumeConversion as n, markConversionPending as r, SourcingBrief as t };
