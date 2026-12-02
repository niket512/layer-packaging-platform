import { i as __toESM } from "../_runtime.mjs";
import { t as cn } from "./utils-C_uf36nf.mjs";
import { n as supabase } from "./client-C_2YsBK2.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Input } from "./input-DZABqqwC.mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { n as SignInBox, r as useSession, t as AppShell } from "./AppShell-Dp_FNavy.mjs";
import { D as MessageSquare, F as LayoutTemplate, P as ListChecks, T as MousePointer2, V as Image, _ as RefreshCw, _t as ArrowLeft, b as Phone, ct as ChartColumn, h as Search, i as Users, p as ShieldCheck, vt as Activity } from "../_libs/lucide-react.mjs";
import { a as SelectValue, i as SelectTrigger, n as SelectContent, r as SelectItem, t as Select } from "./reference-spout-pouch-CwFiWKKD.mjs";
import { n as CATEGORIES, t as BOX_DESIGNS } from "./packaging-catalogue-D9AoQApQ.mjs";
import { n as SHEET_DESIGNS, t as POUCH_DESIGNS } from "./sheet-catalogue-D79ZVtsP.mjs";
import { i as journeyFields } from "./visitor-metrics-lPaoJkG6.mjs";
import { t as BRIEF_LABELS } from "./sourcing-BsioEI0I.mjs";
import { i as TabsTrigger$1, n as TabsContent$1, r as TabsList$1, t as Tabs$1 } from "../_libs/radix-ui__react-tabs.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/AdminChats-DQi31h-3.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
var Tabs = Tabs$1;
var TabsList = import_react.forwardRef(({ className, ...props }, ref) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TabsList$1, {
	ref,
	className: cn("inline-flex h-10 items-center justify-center rounded-md bg-muted p-1 text-muted-foreground", className),
	...props
}));
TabsList.displayName = TabsList$1.displayName;
var TabsTrigger = import_react.forwardRef(({ className, ...props }, ref) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TabsTrigger$1, {
	ref,
	className: cn("inline-flex items-center justify-center whitespace-nowrap rounded-sm px-3 py-1.5 text-sm font-medium ring-offset-background transition-all data-[state=active]:bg-background data-[state=active]:text-foreground data-[state=active]:shadow-sm focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50", className),
	...props
}));
TabsTrigger.displayName = TabsTrigger$1.displayName;
var TabsContent = import_react.forwardRef(({ className, ...props }, ref) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TabsContent$1, {
	ref,
	className: cn("mt-2 ring-offset-background focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2", className),
	...props
}));
TabsContent.displayName = TabsContent$1.displayName;
var has = (row, step) => row.steps[step] !== void 0;
var formStep = (row, step) => row.journey?.some((e) => e.kind === "form_step" && e.step === step) === true;
var filled = (row) => row.journey?.some((e) => e.kind === "field" && e.filled && e.field !== "family" && e.step) === true;
var startedRequest = (row) => has(row, "first_message") || filled(row) || [
	"2",
	"3",
	"4"
].some((step) => formStep(row, step)) || [
	"questions_shown",
	"brief_shown",
	"contact_shown",
	"contact_submitted",
	"request_saved"
].some((step) => has(row, step));
function buildStages(rows, definitions) {
	return definitions.map((definition, index) => {
		const reached = rows.filter(definition.matches);
		const later = definitions.slice(index + 1);
		const remaining = later.length ? reached.filter((row) => !later.some((stage) => stage.matches(row))) : [];
		return {
			id: definition.id,
			label: definition.label,
			rows: reached,
			continued: later.length ? reached.length - remaining.length : reached.length,
			remaining
		};
	});
}
function visitorFunnels(rows) {
	const request = rows.filter((row) => has(row, "page_opened"));
	const form = rows.filter((row) => row.journey?.some((e) => e.kind === "form_step"));
	const combined = form.some((row) => row.journey?.some((e) => e.kind === "form_step" && e.category === "form-v2-2step"));
	const chat = rows.filter((row) => has(row, "first_message") || row.journey?.some((e) => e.kind === "page" && e.path === "/request-form") || ["questions_shown", "design_shown"].some((step) => has(row, step)));
	return {
		overall: buildStages(rows, [
			{
				id: "visits",
				label: "Tracked visits",
				matches: () => true
			},
			{
				id: "request",
				label: "Opened a request page",
				matches: (row) => has(row, "page_opened")
			},
			{
				id: "started",
				label: "Started a request",
				matches: startedRequest
			},
			{
				id: "review",
				label: "Reached review / WhatsApp",
				matches: (row) => has(row, "brief_shown") || has(row, "contact_shown")
			},
			{
				id: "contact",
				label: "Submitted contact",
				matches: (row) => has(row, "contact_submitted")
			},
			{
				id: "saved",
				label: "Enquiry saved",
				matches: (row) => has(row, "request_saved")
			}
		]),
		form: buildStages(form, [
			{
				id: "form1",
				label: "1 · Box type",
				matches: (row) => formStep(row, "1")
			},
			{
				id: "form2",
				label: combined ? "2 · Project details & contact" : "2 · Project details",
				matches: (row) => formStep(row, "2")
			},
			...!combined || form.some((row) => formStep(row, "3")) ? [{
				id: "form3",
				label: combined ? "3 · Contact (previous form)" : "3 · Contact & submit",
				matches: (row) => formStep(row, "3")
			}] : [],
			...form.some((row) => formStep(row, "4")) ? [{
				id: "form4",
				label: "4 · Review (historical visits)",
				matches: (row) => formStep(row, "4")
			}] : [],
			{
				id: "formContact",
				label: "Submitted contact",
				matches: (row) => has(row, "contact_submitted")
			},
			{
				id: "formSaved",
				label: "Enquiry saved",
				matches: (row) => has(row, "request_saved")
			}
		]),
		chat: buildStages(chat, [
			{
				id: "chatPage",
				label: "Opened chat / sent a message",
				matches: () => true
			},
			{
				id: "chatStart",
				label: "Sent first message",
				matches: (row) => has(row, "first_message")
			},
			{
				id: "chatQuestions",
				label: "Shown packaging questions",
				matches: (row) => has(row, "questions_shown")
			},
			{
				id: "chatAnswers",
				label: "Answered / skipped questions",
				matches: (row) => has(row, "questions_answered") || has(row, "questions_skipped")
			},
			{
				id: "chatDesign",
				label: "Shown design question",
				matches: (row) => has(row, "design_shown")
			},
			{
				id: "chatDesignAnswer",
				label: "Answered design question",
				matches: (row) => has(row, "design_answered")
			},
			{
				id: "chatBrief",
				label: "Shown packaging brief",
				matches: (row) => has(row, "brief_shown")
			},
			{
				id: "chatWhatsApp",
				label: "Asked for WhatsApp",
				matches: (row) => has(row, "contact_shown")
			},
			{
				id: "chatContact",
				label: "Submitted contact",
				matches: (row) => has(row, "contact_submitted")
			},
			{
				id: "chatSaved",
				label: "Enquiry saved",
				matches: (row) => has(row, "request_saved")
			}
		]),
		requestCount: request.length,
		formCount: form.length,
		chatCount: chat.length
	};
}
function inIndiaToday(row, now = /* @__PURE__ */ new Date()) {
	const day = (date) => date.toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
	return day(new Date(row.created_at)) === day(now);
}
var ADMIN_FIELD_LABELS = {
	family: "Packaging type",
	format: "Box type",
	quantity: "Quantity",
	size: "Box dimensions",
	printing: "Printing",
	material: "Material",
	wall: "Board strength",
	closure: "Closure",
	finishing: "Finishing",
	delivery: "Delivery city / PIN",
	notes: "Message / Project Details",
	phone: "WhatsApp number",
	photos: "Reference images"
};
var ADMIN_FORM_STEPS = [
	"Box type",
	"Project details",
	"Contact & submit"
];
var actions = {
	page_opened: "Request page opened",
	category_selected: "Packaging selected",
	composer_focused: "Chat input opened",
	first_message: "First message sent",
	questions_shown: "Packaging questions displayed",
	questions_answered: "Packaging questions answered",
	questions_skipped: "Packaging questions skipped",
	design_shown: "Design question displayed",
	design_answered: "Design question answered",
	brief_shown: "Packaging brief displayed",
	contact_shown: "WhatsApp field displayed",
	contact_submitted: "Contact submitted",
	request_saved: "Enquiry saved"
};
var pages = {
	"/": "Box enquiry form",
	"/request-form": "Sourcing chat",
	"/sourcing": "Sourcing request",
	"/designs": "Design catalogue",
	"/designs/flexible-pouches": "Pouch catalogue",
	"/designs/corrugated-boxes": "Box catalogue"
};
var adminPageLabel = (path) => pages[path] ?? path;
function adminJourneyLabel(event) {
	if (event.kind === "page") return `Opened ${adminPageLabel(event.path)}`;
	if (event.kind === "form_step") {
		const name = event.category === "form-v2-2step" ? ["Box type", "Project details & contact"][Number(event.step) - 1] : event.category === "form-v2" ? ADMIN_FORM_STEPS[Number(event.step) - 1] : void 0;
		return `Form step ${event.step}${name ? ` · ${name}` : ""}`;
	}
	if (event.kind === "field") return `${event.filled ? "Filled" : "Cleared"} ${ADMIN_FIELD_LABELS[event.field ?? ""] ?? "field"}`;
	if (event.kind === "form_error") return event.reason === "format_required" ? "Box type required" : event.reason === "phone_invalid" ? "WhatsApp number needs correction" : event.reason === "details_invalid" ? "Project details need correction" : "Enquiry could not be saved";
	if (event.kind === "funnel") return actions[event.step ?? ""] ?? (event.step ?? "").replace(/_/g, " ");
	return event.kind === "viewed" ? "Catalogue card viewed" : event.kind === "opened" ? "Design details opened" : "Design used";
}
function lastSessionAction(row) {
	const last = row.journey?.at(-1);
	if (last) return adminJourneyLabel(last);
	const step = Object.entries(row.steps).sort((a, b) => Number(b[1]) - Number(a[1]))[0]?.[0];
	return step ? actions[step] ?? step.replace(/_/g, " ") : "Catalogue browsing";
}
function FunnelTable({ title, stages, onInspect }) {
	const base = stages[0]?.rows.length ?? 0;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		className: "min-w-0",
		"aria-label": title,
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
			className: "mb-3 text-base font-semibold",
			children: title
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: "overflow-x-auto",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("table", {
				className: "w-full min-w-[470px] text-left text-sm",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("thead", {
					className: "border-b border-border text-xs text-muted-foreground",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", { children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
							className: "py-2",
							children: "Stage"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
							className: "px-3",
							children: "Visits"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
							className: "px-3",
							children: "% of entry"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
							className: "px-3",
							children: "No further progress"
						})
					] })
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("tbody", { children: stages.map((stage, index) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", {
					className: "border-b border-border/60",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("td", {
							className: "py-3",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
								className: "flex items-start gap-2 font-medium",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "flex h-6 w-6 shrink-0 items-center justify-center rounded bg-accent text-xs text-primary",
									children: index + 1
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: stage.label })]
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								className: "mt-2 h-1.5 w-full overflow-hidden rounded-full bg-muted",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
									className: "h-full bg-primary",
									style: { width: `${stage.rows.length / Math.max(base, stage.rows.length, 1) * 100}%` }
								})
							})]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
							className: "px-3",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
								variant: "link",
								size: "sm",
								className: "h-auto px-0 tabular-nums",
								disabled: !stage.rows.length,
								onClick: () => onInspect(stage.label, stage.rows),
								children: stage.rows.length
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
							className: "px-3 tabular-nums",
							children: base ? `${Math.round(stage.rows.length / base * 100)}%` : "—"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
							className: "px-3",
							children: index === stages.length - 1 ? "—" : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
								variant: "link",
								size: "sm",
								className: "h-auto px-0 tabular-nums",
								disabled: !stage.remaining.length,
								onClick: () => onInspect(`No further progress · ${stage.label}`, stage.remaining),
								children: [stage.remaining.length, stage.rows.length > 0 ? ` (${Math.round(stage.remaining.length / stage.rows.length * 100)}%)` : ""]
							})
						})
					]
				}, stage.id)) })]
			})
		})]
	});
}
function FullVisitorFunnel({ rows, onInspect }) {
	const funnel = visitorFunnels(rows);
	const browse = [
		["Viewed catalogue cards", rows.filter((row) => row.viewed > 0)],
		["Opened design details", rows.filter((row) => row.opened > 0)],
		["Clicked Use design", rows.filter((row) => row.selected > 0)],
		["Used design → started request", rows.filter((row) => row.selected > 0 && funnel.overall[2]?.rows.includes(row))],
		["Used design → saved enquiry", rows.filter((row) => row.selected > 0 && row.steps.request_saved !== void 0)]
	];
	const detailed = rows.filter((row) => row.journey?.length);
	const completed = detailed.filter((row) => journeyFields(row.journey ?? []).length > 0);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "my-6 space-y-7",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(FunnelTable, {
				title: "Visit → saved enquiry",
				stages: funnel.overall,
				onInspect
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "text-xs leading-relaxed text-muted-foreground",
				children: "Counts are visits, not people. “Started a request” includes later observed request progress when early interaction was not recorded. “No further progress” includes active visits and is not a confirmed exit. Optional steps may be bypassed; they are not counted as viewed. Only saved enquiries are conversions."
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "grid gap-7 xl:grid-cols-2",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(FunnelTable, {
					title: `Box enquiry form · ${funnel.formCount} visits`,
					stages: funnel.form,
					onInspect
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(FunnelTable, {
					title: `Sourcing chat · ${funnel.chatCount} visits`,
					stages: funnel.chat,
					onInspect
				})]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "text-xs text-muted-foreground",
				children: "Form steps are available only for visits with recorded form journeys. Chat includes observed chat-page visits and first messages. A visit using both paths appears in both; saved outcomes are session-wide, not attributed to one path."
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("details", {
				className: "border-t border-border pt-4",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("summary", {
					className: "cursor-pointer text-sm font-semibold",
					children: "Catalogue engagement & validation issues"
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "mt-4 grid gap-7 lg:grid-cols-2",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
						"aria-label": "Design browsing funnel",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
								className: "mb-3 text-base font-semibold",
								children: "Design browsing & enquiry outcomes"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dl", {
								className: "divide-y divide-border",
								children: browse.map(([label, matching]) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									className: "flex items-center justify-between gap-3 py-2",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
										className: "text-sm",
										children: label
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", { children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
										variant: "link",
										size: "sm",
										disabled: !matching.length,
										onClick: () => onInspect(label, matching),
										children: [matching.length, " visits"]
									}) })]
								}, label))
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "mt-3 text-xs text-muted-foreground",
								children: "Design browsing is optional, not a required step before requesting. Details and Use design can be clicked independently."
							})
						]
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
						"aria-label": "Form completion and blockers",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
								className: "mb-3 text-base font-semibold",
								children: "Field completion & validation issues"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("dl", {
								className: "divide-y divide-border",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									className: "flex items-center justify-between gap-3 py-2",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
										className: "text-sm",
										children: "Visits with filled fields"
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
										variant: "link",
										size: "sm",
										disabled: !completed.length,
										onClick: () => onInspect("Visits with filled fields", completed),
										children: completed.length
									}) })]
								}), [
									"format_required",
									"phone_invalid",
									"details_invalid",
									"save_failed"
								].map((reason) => {
									const matching = detailed.filter((row) => row.journey?.some((e) => e.kind === "form_error" && e.reason === reason));
									return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
										className: "flex items-center justify-between gap-3 py-2",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
											className: "text-sm",
											children: reason === "format_required" ? "Box type missing" : reason === "phone_invalid" ? "Invalid contact number" : reason === "details_invalid" ? "Project details incomplete" : "Save attempt failed"
										}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", { children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
											variant: "link",
											size: "sm",
											disabled: !matching.length,
											onClick: () => onInspect(reason === "format_required" ? "Box type missing" : reason === "phone_invalid" ? "Invalid contact number" : reason === "details_invalid" ? "Project details incomplete" : "Save attempt failed", matching),
											children: [matching.length, " visits"]
										}) })]
									}, reason);
								})]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
								className: "mt-3 text-xs text-muted-foreground",
								children: [
									"Blockers may have been resolved later. Field counts reflect the latest recorded filled state, not field values. ",
									detailed.length,
									" of ",
									rows.length,
									" visits have detailed journeys."
								]
							})
						]
					})]
				})]
			})
		]
	});
}
var designs = [
	...SHEET_DESIGNS,
	...BOX_DESIGNS,
	...POUCH_DESIGNS
];
var time = (value) => new Date(value).toLocaleString("en-IN", {
	timeZone: "Asia/Kolkata",
	day: "numeric",
	month: "short",
	hour: "2-digit",
	minute: "2-digit",
	second: "2-digit"
});
function journeyLabel(event) {
	const label = adminJourneyLabel(event);
	return event.design ? `${label}: ${designs.find((d) => d.id === event.design)?.name ?? event.design}` : label;
}
function SessionJourney({ row }) {
	const events = row.journey ?? [];
	const last = events.at(-1);
	const filled = journeyFields(events);
	const saved = row.steps.request_saved !== void 0;
	const active = Date.now() - new Date(row.updated_at).getTime() < 18e5;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		"aria-label": "Session journey",
		className: "mt-4 border-t border-border pt-4",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("h3", {
				className: "text-lg font-semibold",
				children: ["Session ", row.id.slice(0, 8)]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
				className: "mt-1 text-xs text-muted-foreground",
				children: [
					time(row.created_at),
					" IST · ",
					row.device,
					" · ",
					row.source.replace(/_/g, " ")
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dl", {
				className: "my-4 grid grid-cols-2 gap-3 sm:grid-cols-4",
				children: [
					["Catalogue cards viewed", row.viewed],
					["Detail clicks", events.filter((e) => e.kind === "opened").length],
					["Use design clicks", events.filter((e) => e.kind === "selected").length],
					["Fields currently filled", filled.length]
				].map(([label, count]) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
					className: "text-xs text-muted-foreground",
					children: label
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
					className: "text-xl font-semibold",
					children: count
				})] }, label))
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "text-sm font-medium",
				children: saved ? "Request saved" : active ? "Recent activity — may still be browsing" : "Inactive — no saved request"
			}),
			last && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
				className: "mt-1 text-sm",
				children: ["Last observed: ", journeyLabel(last)]
			}),
			filled.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
				className: "mt-2 text-xs text-muted-foreground",
				children: ["Filled fields: ", filled.map((f) => ADMIN_FIELD_LABELS[f]).join(" · ")]
			}),
			!events.length ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "mt-3 text-sm text-muted-foreground",
				children: "No detailed actions were recorded for this visit."
			}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
				className: "mt-4 max-h-[520px] space-y-0 overflow-y-auto",
				children: events.map((event, index) => {
					const design = designs.find((d) => d.id === event.design);
					const category = event.family ? CATEGORIES[event.family].find((c) => c.id === event.category)?.label : void 0;
					return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
						className: "flex gap-3 border-b border-border py-3",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "mt-1 h-2 w-2 shrink-0 rounded-full bg-primary" }),
							design && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
								src: design.image,
								alt: design.name,
								loading: "lazy",
								className: "h-12 w-12 shrink-0 rounded object-contain"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "min-w-0",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "break-words text-sm font-medium",
									children: journeyLabel(event)
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
									className: "mt-1 text-xs text-muted-foreground",
									children: [
										time(event.at),
										" IST · ",
										adminPageLabel(event.path),
										event.position ? ` · Position #${event.position}` : "",
										category ? ` · ${category}` : "",
										event.kind === "field" ? ` · Step ${event.step}` : ""
									]
								})]
							})
						]
					}, index);
				})
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
				className: "mt-3 text-xs text-muted-foreground",
				children: ["Positions refer to the displayed, filtered catalogue. Field values are not recorded. The last observed action is not proof of an exact exit. ", events.length >= 1e3 ? "This visit reached the 1,000-action recording limit." : ""]
			})
		]
	});
}
function inAdminDateRange(timestamp, range) {
	if (!range.from && !range.to) return true;
	if (range.from && range.to && range.from > range.to) return false;
	const time = Date.parse(timestamp);
	if (!Number.isFinite(time)) return false;
	return (!range.from || time >= Date.parse(`${range.from}T00:00:00+05:30`)) && (!range.to || time <= Date.parse(`${range.to}T23:59:59.999+05:30`));
}
var ADMIN_SOURCES = [
	["all", "All sources"],
	["paid_search", "Google / paid search"],
	["organic_search", "Organic search"],
	["direct", "Direct"],
	["social", "Social"],
	["referral", "Referral"],
	["email", "Email"],
	["other_campaign", "Other campaign"],
	["unknown", "Source not recorded"]
];
function matchesAdminSource(source, filter) {
	return filter === "all" || (source || "unknown") === filter;
}
var lpPaths = /* @__PURE__ */ new Set([
	"/lp/a",
	"/lp/b",
	"/lp/thanks"
]);
var validPath = (path) => typeof path === "string" && path.startsWith("/") && path.length <= 200;
/** Counts each visit once per opened page; landing is the earliest recorded page event. */
function visitorPageReport(rows, metadata) {
	const lpById = new Map(metadata.map((row) => [row.id, row]));
	const pages = /* @__PURE__ */ new Map();
	let withoutPageHistory = 0;
	let withoutLandingHistory = 0;
	for (const row of rows) {
		const lp = lpById.get(row.id);
		if (lp?.internal) continue;
		const events = (row.journey ?? []).filter((event) => event.kind === "page" && validPath(event.path)).map((event) => ({
			path: event.path,
			at: event.at
		}));
		const opened = new Set(events.map((event) => event.path));
		Object.keys(row.scroll_depth).filter(validPath).forEach((path) => opened.add(path));
		if (lp) {
			for (const event of lp.lp_events) if (event.name === "page_view" && lpPaths.has(String(event.page))) {
				const path = String(event.page);
				events.push({
					path,
					at: event.t
				});
				opened.add(path);
			}
			const fallback = lp.landing_version === "a" || lp.landing_version === "b" ? `/lp/${lp.landing_version}` : null;
			if (fallback && ![...opened].some((path) => path.startsWith("/lp/"))) {
				opened.add(fallback);
				events.push({
					path: fallback,
					at: new Date(row.created_at).getTime()
				});
			}
		}
		if (!opened.size) withoutPageHistory++;
		const landing = events.sort((a, b) => a.at - b.at)[0]?.path;
		if (!landing) withoutLandingHistory++;
		for (const path of opened) {
			const page = pages.get(path) ?? {
				visits: /* @__PURE__ */ new Set(),
				landings: /* @__PURE__ */ new Set(),
				saved: /* @__PURE__ */ new Set()
			};
			page.visits.add(row.id);
			if (landing === path) page.landings.add(row.id);
			if (row.steps.request_saved !== void 0) page.saved.add(row.id);
			pages.set(path, page);
		}
	}
	return {
		pages: [...pages.entries()].map(([path, page]) => ({
			path,
			visitIds: [...page.visits],
			landingIds: [...page.landings],
			savedIds: [...page.saved]
		})).sort((a, b) => b.visitIds.length - a.visitIds.length || a.path.localeCompare(b.path)),
		withoutPageHistory,
		withoutLandingHistory
	};
}
function VisitorAnalytics({ sessionId, dateRange = {
	from: "",
	to: ""
}, sourceFilter, onSourceChange }) {
	const customDates = Boolean(dateRange.from || dateRange.to);
	const [chosen, setChosen] = (0, import_react.useState)(null);
	const [view, setView] = (0, import_react.useState)("funnel");
	const [inspection, setInspection] = (0, import_react.useState)(null);
	const [rows, setRows] = (0, import_react.useState)([]);
	const [days, setDays] = (0, import_react.useState)("7");
	const [device, setDevice] = (0, import_react.useState)("all");
	const [localSource, setLocalSource] = (0, import_react.useState)("all");
	const source = sourceFilter ?? localSource;
	const setSource = onSourceChange ?? setLocalSource;
	const [error, setError] = (0, import_react.useState)("");
	const [busy, setBusy] = (0, import_react.useState)(false);
	const [pageMetadata, setPageMetadata] = (0, import_react.useState)([]);
	const [pageState, setPageState] = (0, import_react.useState)("idle");
	const refresh = async () => {
		setBusy(true);
		const { data, error: reportError } = await supabase.rpc("visitor_behaviour_report", { _days: customDates ? 90 : days === "today" ? 2 : Number(days) });
		if (reportError) setError("Couldn’t load visitor activity. Please refresh.");
		else {
			setRows(data?.sessions ?? []);
			setError("");
		}
		setBusy(false);
	};
	(0, import_react.useEffect)(() => {
		refresh();
		const timer = window.setInterval(() => void refresh(), 15e3);
		return () => window.clearInterval(timer);
	}, [days, customDates]);
	(0, import_react.useEffect)(() => {
		setInspection(null);
		setChosen(null);
	}, [
		dateRange.from,
		dateRange.to,
		source,
		device
	]);
	(0, import_react.useEffect)(() => {
		if (sessionId) {
			setChosen(sessionId);
			setView("sessions");
		}
	}, [sessionId]);
	(0, import_react.useEffect)(() => {
		if (view !== "pages") return;
		let live = true;
		const loadPages = async () => {
			setPageState("loading");
			const all = [];
			for (let offset = 0;; offset += 500) {
				const result = await supabase.from("visitor_behaviour").select("id,landing_version,internal,lp_events").not("landing_version", "is", null).order("created_at", { ascending: false }).range(offset, offset + 499);
				if (result.error) {
					if (live) setPageState("error");
					return;
				}
				all.push(...result.data);
				if (result.data.length < 500) break;
			}
			if (live) {
				setPageMetadata(all);
				setPageState("ok");
			}
		};
		loadPages();
		return () => {
			live = false;
		};
	}, [view]);
	const filtered = rows.filter((row) => (customDates ? inAdminDateRange(row.created_at, dateRange) : days !== "today" || inIndiaToday(row)) && (device === "all" || row.device === device) && matchesAdminSource(row.source, source));
	const pageReport = visitorPageReport(filtered, pageMetadata);
	const sessionRows = inspection ? filtered.filter((row) => inspection.ids.includes(row.id)) : filtered;
	const chosenRow = filtered.find((row) => row.id === chosen);
	const sum = (key) => filtered.reduce((total, row) => total + row[key], 0);
	const inspect = (label, matching) => {
		setInspection({
			label,
			ids: matching.map((row) => row.id)
		});
		setChosen(null);
		setView("sessions");
	};
	const metrics = [
		{
			label: "Tracked visits",
			count: filtered.length,
			icon: Users
		},
		{
			label: "Enquiries saved",
			count: filtered.filter((row) => row.steps.request_saved !== void 0).length,
			icon: ListChecks
		},
		{
			label: "Design cards viewed",
			count: sum("viewed"),
			icon: Image
		},
		{
			label: "Designs used",
			count: sum("selected"),
			icon: MousePointer2
		}
	];
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		"aria-label": "Visitor activity",
		className: "mb-6",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "flex flex-wrap items-center justify-between gap-3",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
					className: "text-xl font-semibold",
					children: "Visitor activity"
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "flex flex-wrap gap-2",
					children: [
						customDates ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "self-center text-xs text-muted-foreground",
							children: "Selected dates · up to 90 days of history"
						}) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Select, {
							value: days,
							onValueChange: (value) => {
								setDays(value);
								setInspection(null);
								setChosen(null);
							},
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectTrigger, {
								"aria-label": "Activity period",
								className: "w-36",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectValue, {})
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(SelectContent, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectItem, {
								value: "today",
								children: "Today (IST)"
							}), [
								7,
								30,
								90
							].map((day) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(SelectItem, {
								value: String(day),
								children: [
									"Last ",
									day,
									" days"
								]
							}, day))] })]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Select, {
							value: device,
							onValueChange: setDevice,
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectTrigger, {
								"aria-label": "Device filter",
								className: "w-36",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectValue, {})
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectContent, { children: [
								"all",
								"mobile",
								"tablet",
								"desktop"
							].map((value) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectItem, {
								value,
								children: value === "all" ? "All devices" : value.charAt(0).toUpperCase() + value.slice(1)
							}, value)) })]
						}),
						sourceFilter === void 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Select, {
							value: source,
							onValueChange: setSource,
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectTrigger, {
								"aria-label": "Traffic filter",
								className: "w-52",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectValue, {})
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectContent, { children: ADMIN_SOURCES.map(([value, label]) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectItem, {
								value,
								children: label
							}, value)) })]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							variant: "outline",
							size: "icon",
							disabled: busy,
							"aria-label": "Refresh visitor activity",
							title: "Refresh visitor activity",
							onClick: () => void refresh(),
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RefreshCw, { className: busy ? "animate-spin" : "" })
						})
					]
				})]
			}),
			error && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				role: "alert",
				className: "mt-3 text-sm text-destructive",
				children: error
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dl", {
				className: "my-5 grid grid-cols-2 gap-3 lg:grid-cols-4",
				children: metrics.map(({ label, count, icon: Icon }) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "rounded-lg border border-border bg-background p-4",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("dt", {
						className: "flex items-center justify-between gap-2 text-xs text-muted-foreground",
						children: [label, /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Icon, { className: "h-4 w-4 shrink-0" })]
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
						className: "mt-2 text-3xl font-semibold tabular-nums",
						children: count
					})]
				}, label))
			}),
			busy && !rows.length && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				role: "status",
				className: "py-3 text-sm text-muted-foreground",
				children: "Loading visitor activity…"
			}),
			!busy && !error && !filtered.length && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "py-3 text-sm text-muted-foreground",
				children: "No tracked visits match this period and filters."
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Tabs, {
				value: view,
				onValueChange: setView,
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(TabsList, {
						"aria-label": "Visitor report views",
						className: "h-auto max-w-full flex-wrap",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TabsTrigger, {
								value: "funnel",
								children: "Funnel"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TabsTrigger, {
								value: "pages",
								children: "Pages"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(TabsTrigger, {
								value: "sessions",
								children: ["Sessions · ", sessionRows.length]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TabsTrigger, {
								value: "scroll",
								children: "Scroll reach"
							})
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TabsContent, {
						value: "funnel",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(FullVisitorFunnel, {
							rows: filtered,
							onInspect: inspect
						})
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(TabsContent, {
						value: "pages",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "my-4",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
									className: "text-base font-semibold",
									children: "Pages opened"
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
									className: "mt-1 text-sm text-muted-foreground",
									children: [
										ADMIN_SOURCES.find(([value]) => value === source)?.[1] ?? source,
										" · ",
										device === "all" ? "all devices" : device,
										" · each visit counts once per page"
									]
								})]
							}),
							pageState === "loading" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								role: "status",
								className: "mb-3 text-sm text-muted-foreground",
								children: "Adding landing-page history…"
							}),
							pageState === "error" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								role: "alert",
								className: "mb-3 text-sm text-destructive",
								children: "Landing-page paths couldn’t be loaded. Other pages are still shown."
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "overflow-x-auto rounded-lg border border-border bg-background",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("table", {
									className: "w-full min-w-[680px] text-left text-sm",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("thead", {
										className: "bg-muted text-xs text-muted-foreground",
										children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", { children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
												className: "px-4 py-3 font-medium",
												children: "Page"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
												className: "px-3 font-medium",
												children: "Visits that opened it"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
												className: "px-3 font-medium",
												children: "First landing page"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
												className: "px-3 font-medium",
												children: "Visits with enquiry saved"
											})
										] })
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("tbody", { children: pageReport.pages.map((page) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", {
										className: "border-t border-border",
										children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("td", {
												className: "px-4 py-3",
												children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
													className: "block font-medium",
													children: adminPageLabel(page.path)
												}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
													className: "mt-0.5 block text-xs text-muted-foreground",
													children: page.path
												})]
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
												className: "px-3 tabular-nums",
												children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
													variant: "link",
													size: "sm",
													className: "h-auto px-0",
													"aria-label": `View visits that opened ${page.path}`,
													onClick: () => inspect(`Opened ${adminPageLabel(page.path)}`, filtered.filter((row) => page.visitIds.includes(row.id))),
													children: page.visitIds.length
												})
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
												className: "px-3 tabular-nums",
												children: page.landingIds.length
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
												className: "px-3 tabular-nums",
												children: page.savedIds.length
											})
										]
									}, page.path)) })]
								}), !pageReport.pages.length && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "p-6 text-sm text-muted-foreground",
									children: "No page openings match this selection."
								})]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
								className: "mt-3 text-xs leading-relaxed text-muted-foreground",
								children: [
									"A visit can appear on several pages. “First landing page” uses the earliest recorded opening; “Visits with enquiry saved” includes enquiries saved later in those visits and does not attribute the enquiry to that page.",
									pageReport.withoutPageHistory > 0 ? ` ${pageReport.withoutPageHistory} visits have no recorded page history.` : "",
									pageReport.withoutLandingHistory > 0 ? ` ${pageReport.withoutLandingHistory} visits have no identifiable first landing page.` : ""
								]
							})
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(TabsContent, {
						value: "sessions",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "my-4 flex flex-wrap items-center justify-between gap-3",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
									className: "text-base font-semibold",
									children: chosenRow ? `Visit ${chosenRow.id.slice(0, 8)}` : inspection ? inspection.label : "Session journeys"
								}), chosenRow ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
									variant: "outline",
									size: "sm",
									onClick: () => setChosen(null),
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowLeft, { className: "h-4 w-4" }), "Back to sessions"]
								}) : inspection && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
									variant: "outline",
									size: "sm",
									onClick: () => setInspection(null),
									children: "All sessions"
								})]
							}),
							chosenRow ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SessionJourney, { row: chosenRow }) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "max-h-[640px] overflow-auto rounded-lg border border-border bg-background",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("table", {
									className: "w-full min-w-[720px] text-left text-sm",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("thead", {
										className: "sticky top-0 bg-muted text-xs text-muted-foreground",
										children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", { children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
												className: "px-4 py-3",
												children: "Visit / started (IST)"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
												className: "px-3",
												children: "Device / traffic source"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
												className: "px-3",
												children: "Last recorded action"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
												className: "px-3",
												children: "Fields filled"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
												className: "px-3",
												children: "Designs viewed / opened / used"
											})
										] })
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("tbody", { children: sessionRows.map((row) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", {
										className: "border-t border-border hover:bg-muted/50",
										children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("td", {
												className: "px-4 py-3",
												children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
													variant: "link",
													size: "sm",
													className: "h-auto px-0",
													onClick: () => setChosen(row.id),
													children: ["Visit ", row.id.slice(0, 8)]
												}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
													className: "mt-1 block whitespace-nowrap text-xs text-muted-foreground",
													children: new Date(row.created_at).toLocaleString("en-IN", {
														timeZone: "Asia/Kolkata",
														day: "numeric",
														month: "short",
														hour: "2-digit",
														minute: "2-digit"
													})
												})]
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("td", {
												className: "px-3 text-xs",
												children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
													className: "block capitalize",
													children: row.device
												}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
													className: "mt-1 block text-muted-foreground",
													children: ADMIN_SOURCES.find(([value]) => value === row.source)?.[1] ?? row.source.replace(/_/g, " ")
												})]
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
												className: "max-w-60 px-3 text-xs",
												children: lastSessionAction(row)
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
												className: "px-3 tabular-nums",
												children: row.journey?.length ? journeyFields(row.journey).length : "Not recorded"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("td", {
												className: "px-3 tabular-nums",
												children: [
													row.viewed,
													" / ",
													row.opened,
													" / ",
													row.selected
												]
											})
										]
									}, row.id)) })]
								}), !sessionRows.length && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "p-6 text-sm text-muted-foreground",
									children: "No sessions match this selection."
								})]
							}),
							chosen && !chosenRow && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "mt-3 text-sm text-muted-foreground",
								children: "This visit is outside the selected period or filters. Select a longer period or all devices."
							})
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(TabsContent, {
						value: "scroll",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
							className: "my-4 text-base font-semibold",
							children: "Page scroll reach"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							className: "overflow-x-auto",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("table", {
								className: "w-full min-w-[420px] text-left text-sm",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("thead", {
									className: "text-xs text-muted-foreground",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
										className: "py-3",
										children: "Page"
									}), [
										25,
										50,
										75,
										100
									].map((depth) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("th", {
										className: "px-3",
										children: [depth, "%"]
									}, depth))] })
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("tbody", { children: [
									"/",
									"/sourcing",
									"/designs",
									"/designs/flexible-pouches"
								].map((path) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", {
									className: "border-t border-border",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
										className: "py-3",
										children: adminPageLabel(path)
									}), [
										25,
										50,
										75,
										100
									].map((depth) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
										className: "px-3 tabular-nums",
										children: filtered.filter((row) => (row.scroll_depth[path] ?? 0) >= depth).length
									}, depth))]
								}, path)) })]
							})
						})]
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("details", {
				className: "mt-5 border-t border-border pt-4 text-xs text-muted-foreground",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("summary", {
					className: "cursor-pointer font-medium",
					children: "Measurement notes"
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "mt-2 leading-relaxed",
					children: "Visits reset after 30 minutes of inactivity. Last recorded actions and no further progress are not confirmed exits. Only saved enquiries count as conversions. Form step names reflect the current form; untagged timeline events show step numbers only. Design views count unique cards at least half visible for one second. Field values, messages, photos and phone numbers are excluded from visitor reports. Scroll reach may vary as designs load. Historical visits without tracking cannot be recovered."
				})]
			})
		]
	});
}
function chatStats(chat) {
	const messages = chat.transcript.length;
	const photos = chat.transcript.reduce((n, t) => n + (t.images?.length ?? 0), 0) + (chat.images?.length ?? 0);
	const questions = chat.transcript.reduce((n, t) => n + (t.questions?.length ?? 0), 0);
	const minutes = Math.max(0, Math.round((Date.parse(chat.updated_at) - Date.parse(chat.created_at)) / 6e4));
	const lastStage = chat.status === "submitted" ? "submitted" : [...chat.transcript].reverse().find((t) => t.followUp)?.followUp === "phone" ? "asked for phone" : [...chat.transcript].reverse().find((t) => t.followUp)?.followUp === "design" ? "asked for design" : questions ? "answering questions" : "first message";
	const format = chat.brief.find((f) => f.topic === "format")?.value.trim() || "Not captured";
	return {
		messages,
		photos,
		questions,
		minutes,
		briefFields: chat.brief.length,
		lastStage,
		format,
		hasContact: !!chat.contact
	};
}
var pct$1 = (a, b) => b ? Math.round(a / b * 100) : 0;
var tally = (values) => Object.entries(values.reduce((m, v) => ({
	...m,
	[v]: (m[v] ?? 0) + 1
}), {})).sort((a, b) => b[1] - a[1]);
function summariseChats(chats) {
	const stats = chats.map(chatStats);
	const total = chats.length;
	const submitted = chats.filter((c) => c.status === "submitted").length;
	const avg = (key) => total ? Math.round(stats.reduce((n, s) => n + s[key], 0) / total * 10) / 10 : 0;
	const days = /* @__PURE__ */ new Map();
	for (let i = 13; i >= 0; i--) days.set((/* @__PURE__ */ new Date(Date.now() - i * 864e5)).toISOString().slice(0, 10), 0);
	chats.forEach((c) => {
		const d = c.created_at.slice(0, 10);
		if (days.has(d)) days.set(d, days.get(d) + 1);
	});
	const hours = Array.from({ length: 24 }, () => 0);
	chats.forEach((c) => {
		const h = new Date(c.created_at).getHours();
		hours[h] = (hours[h] ?? 0) + 1;
	});
	const withCatalogue = chats.filter((c) => c.cataloguesViewed !== void 0);
	return {
		total,
		submitted,
		ongoing: total - submitted,
		conversion: pct$1(submitted, total),
		withContact: stats.filter((s) => s.hasContact).length,
		withPhotos: stats.filter((s) => s.photos > 0).length,
		cataloguesViewed: withCatalogue.reduce((n, c) => n + (c.cataloguesViewed ?? 0), 0),
		designsUsed: withCatalogue.reduce((n, c) => n + (c.designsUsed ?? 0), 0),
		catalogueLinked: withCatalogue.length,
		avgMessages: avg("messages"),
		avgMinutes: avg("minutes"),
		avgBrief: avg("briefFields"),
		stages: tally(stats.map((s) => s.lastStage)),
		formats: tally(stats.map((s) => s.format)).slice(0, 8),
		topics: tally(chats.flatMap((c) => c.brief.map((f) => f.topic))).slice(0, 10),
		perDay: [...days.entries()],
		perHour: hours
	};
}
function Bars({ rows }) {
	const max = Math.max(1, ...rows.map((r) => r[1]));
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ul", {
		className: "space-y-1.5",
		children: rows.length ? rows.map(([k, v]) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
			className: "text-xs",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "flex justify-between gap-2",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: "truncate",
					children: k
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: "text-muted-foreground",
					children: v
				})]
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "mt-0.5 h-1.5 rounded bg-muted",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
					className: "h-1.5 rounded bg-primary",
					style: { width: `${v / max * 100}%` }
				})
			})]
		}, k)) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("li", {
			className: "text-xs text-muted-foreground",
			children: "No data yet"
		})
	});
}
function ChatAnalytics({ chats }) {
	const s = summariseChats(chats);
	const maxDay = Math.max(1, ...s.perDay.map((d) => d[1]));
	const maxHour = Math.max(1, ...s.perHour);
	const cards = [
		["Conversation records", `${s.total}`],
		["Enquiries saved", `${s.submitted} · ${s.conversion}%`],
		["WhatsApp captured", `${s.withContact}`],
		["Shared photos", `${s.withPhotos}`],
		["Catalogues viewed", `${s.cataloguesViewed}`],
		["Used a design", `${s.designsUsed}`],
		["Avg messages", `${s.avgMessages}`],
		["Avg time (min)", `${s.avgMinutes}`],
		["Avg details captured", `${s.avgBrief}`]
	];
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		"aria-label": "Chat analysis",
		className: "mb-6 space-y-4",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
				className: "text-lg font-semibold",
				children: "Conversation insights"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5",
				children: cards.map(([l, v]) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "rounded-lg border border-border bg-background p-3",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "text-xs text-muted-foreground",
						children: l
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mt-1 text-xl font-semibold",
						children: v
					})]
				}, l))
			}),
			s.catalogueLinked < s.total && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
				className: "text-xs text-muted-foreground",
				children: [
					"Catalogue view and design-use counts are available for ",
					s.catalogueLinked,
					" of ",
					s.total,
					" chats; older chats saved before this tracking are not linked."
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "grid gap-3 md:grid-cols-3",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "min-w-0 border-t border-border py-4",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
							className: "mb-3 text-sm font-semibold",
							children: "Last recorded chat stage"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Bars, { rows: s.stages })]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "min-w-0 border-t border-border py-4",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
							className: "mb-3 text-sm font-semibold",
							children: "Packaging asked for"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Bars, { rows: s.formats })]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "min-w-0 border-t border-border py-4",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
							className: "mb-3 text-sm font-semibold",
							children: "Details most often captured"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Bars, { rows: s.topics.map(([k, v]) => [BRIEF_LABELS[k] ?? k, v]) })]
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "grid gap-3 md:grid-cols-2",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "min-w-0 border-t border-border py-4",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
						className: "mb-3 text-sm font-semibold",
						children: "New chats · last 14 days"
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: "flex h-24 items-end gap-1",
						children: s.perDay.map(([d, v]) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							title: `${d}: ${v}`,
							className: "flex-1 rounded-t bg-primary/80",
							style: { height: `${Math.max(4, v / maxDay * 100)}%` }
						}, d))
					})]
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "min-w-0 border-t border-border py-4",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
							className: "mb-3 text-sm font-semibold",
							children: "Time of day started"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							className: "flex h-24 items-end gap-0.5",
							children: s.perHour.map((v, h) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								title: `${h}:00 — ${v}`,
								className: "flex-1 rounded-t bg-primary/80",
								style: { height: `${Math.max(4, v / maxHour * 100)}%` }
							}, h))
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "mt-1 flex justify-between text-[10px] text-muted-foreground",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "0h" }),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "12h" }),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "23h" })
							]
						})
					]
				})]
			})
		]
	});
}
var LP_FUNNEL = [
	["opened", "Opened the page"],
	["interacted", "Tapped or scrolled"],
	["started", "Picked a box or started typing"],
	["phone", "Reached WhatsApp number"],
	["attempted", "Pressed submit"],
	["saved", "Enquiry saved"]
];
function lpVisitSteps(v) {
	const names = new Set(v.lp_events.map((e) => e.name));
	const s = /* @__PURE__ */ new Set();
	if (names.has("page_view") || v.steps["page_opened"]) s.add("opened");
	if (names.has("first_interaction") || names.has("scroll_depth")) s.add("interacted");
	if (names.has("box_selected") || names.has("field_focus")) s.add("started");
	if (v.lp_events.some((e) => e.name === "step_viewed" && e["step"] === "phone" || e.name === "field_focus" && e["field"] === "phone")) s.add("phone");
	if (names.has("submit_attempt")) s.add("attempted");
	if (names.has("submit_success") || v.steps["request_saved"]) s.add("saved");
	return s;
}
var p75 = (xs) => {
	if (!xs.length) return null;
	const a = [...xs].sort((x, y) => x - y);
	return a[Math.min(a.length - 1, Math.ceil(a.length * .75) - 1)];
};
var bump = (m, k) => {
	m[k] = (m[k] ?? 0) + 1;
};
function lpReport(visits) {
	const funnel = Object.fromEntries(LP_FUNNEL.map(([k]) => [k, 0]));
	const scroll = {
		"25": 0,
		"50": 0,
		"75": 0,
		"100": 0
	};
	const sections = {}, clicks = {}, fieldErrors = {};
	let submitFails = 0, crashVisits = 0;
	const lcp = [], fcp = [], cls = [];
	for (const v of visits) {
		lpVisitSteps(v).forEach((s) => funnel[s]++);
		const once = (bucket, keys) => new Set(keys).forEach((k) => bump(bucket, k));
		once(scroll, v.lp_events.filter((e) => e.name === "scroll_depth").map((e) => String(e["percent"])));
		once(sections, v.lp_events.filter((e) => e.name === "section_viewed").map((e) => String(e["section"])));
		once(clicks, v.lp_events.filter((e) => [
			"cta_click",
			"whatsapp_click",
			"call_click"
		].includes(e.name)).map((e) => `${e.name === "cta_click" ? "" : e.name.replace("_click", "") + ": "}${String(e["location"] ?? e["action"] ?? "other")}`));
		once(fieldErrors, v.lp_events.filter((e) => e.name === "field_error").map((e) => `${String(e["field"])} (${String(e["message"])})`));
		if (v.lp_events.some((e) => e.name === "submit_fail")) submitFails++;
		if (v.lp_events.some((e) => e.name === "page_error")) crashVisits++;
		if (v.perf?.["lcp"]) lcp.push(v.perf["lcp"]);
		if (v.perf?.["fcp"]) fcp.push(v.perf["fcp"]);
		if (typeof v.perf?.["cls"] === "number") cls.push(v.perf["cls"]);
	}
	return {
		visits: visits.length,
		funnel,
		scroll,
		sections,
		clicks,
		fieldErrors,
		submitFails,
		crashVisits,
		speed: {
			lcp: p75(lcp),
			fcp: p75(fcp),
			cls: p75(cls)
		}
	};
}
var pct = (n, d) => d ? `${Math.round(n / d * 100)}%` : "–";
var top = (m, n = 12) => Object.entries(m).sort((a, b) => b[1] - a[1]).slice(0, n);
function LpAnalytics({ dateRange, sourceFilter }) {
	const [rows, setRows] = (0, import_react.useState)([]);
	const [device, setDevice] = (0, import_react.useState)("all");
	const [state, setState] = (0, import_react.useState)("loading");
	(0, import_react.useEffect)(() => {
		let live = true;
		const load = async () => {
			const all = [];
			for (let offset = 0;; offset += 500) {
				const r = await supabase.from("visitor_behaviour").select("id,created_at,device,source,landing_version,internal,steps,lp_events,perf").not("landing_version", "is", null).eq("internal", false).order("created_at", { ascending: false }).range(offset, offset + 499);
				if (r.error) {
					if (live) setState("error");
					return;
				}
				all.push(...r.data);
				if (r.data.length < 500) break;
			}
			if (live) {
				setRows(all);
				setState("ok");
			}
		};
		load();
		const t = window.setInterval(() => void load(), 3e4);
		return () => {
			live = false;
			window.clearInterval(t);
		};
	}, []);
	const filtered = rows.filter((v) => inAdminDateRange(v.created_at, dateRange) && matchesAdminSource(v.source, sourceFilter) && (device === "all" || v.device === device));
	const reports = ["a", "b"].map((ver) => ({
		ver,
		r: lpReport(filtered.filter((v) => v.landing_version === ver))
	}));
	const Card = ({ title, children }) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		className: "rounded-lg border border-border p-4",
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
			className: "mb-3 text-sm font-semibold",
			children: title
		}), children]
	});
	const Table = ({ pick }) => {
		const keys = top({
			...pick(reports[0].r),
			...Object.fromEntries(Object.entries(pick(reports[1].r)).map(([k, v]) => [k, v + (pick(reports[0].r)[k] ?? 0)]))
		});
		if (!keys.length) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
			className: "text-sm text-muted-foreground",
			children: "Nothing recorded yet."
		});
		return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("table", {
			className: "w-full text-sm",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("thead", { children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", {
				className: "text-left text-xs text-muted-foreground",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
						className: "py-1 font-medium",
						children: "Item"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
						className: "font-medium",
						children: "A"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
						className: "font-medium",
						children: "B"
					})
				]
			}) }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("tbody", { children: keys.map(([k]) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", {
				className: "border-t border-border",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
						className: "break-all py-1.5 pr-2",
						children: k.replace(/_/g, " ")
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", { children: pick(reports[0].r)[k] ?? 0 }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", { children: pick(reports[1].r)[k] ?? 0 })
				]
			}, k)) })]
		});
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "space-y-4",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "flex flex-wrap items-center justify-between gap-3",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "text-sm text-muted-foreground",
					children: "Landing pages /lp/a and /lp/b · test visits left out · each visit counted once per row"
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
					className: "flex gap-1",
					role: "group",
					"aria-label": "Device",
					children: [
						"all",
						"mobile",
						"desktop"
					].map((d) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
						type: "button",
						onClick: () => setDevice(d),
						className: `min-h-9 rounded-md border px-3 text-sm ${device === d ? "border-primary bg-accent text-primary" : "border-border"}`,
						children: d === "all" ? "All devices" : d[0].toUpperCase() + d.slice(1)
					}, d))
				})]
			}),
			state === "error" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				role: "alert",
				className: "text-sm text-destructive",
				children: "Couldn’t load landing-page visits."
			}),
			state === "loading" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				role: "status",
				className: "text-sm text-muted-foreground",
				children: "Loading landing-page visits…"
			}),
			state === "ok" && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "grid gap-4 md:grid-cols-2",
				children: reports.map(({ ver, r }) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Card, {
					title: `Version ${ver.toUpperCase()} funnel · ${r.visits} visits`,
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
						className: "space-y-2",
						children: LP_FUNNEL.map(([k, label]) => {
							const n = r.funnel[k];
							return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "flex justify-between text-sm",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: label }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
									className: "font-semibold",
									children: [
										n,
										" ",
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
											className: "font-normal text-muted-foreground",
											children: pct(n, r.visits)
										})
									]
								})]
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								className: "mt-1 h-2 rounded bg-muted",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
									className: "h-2 rounded bg-primary",
									style: { width: pct(n, r.visits) === "–" ? "0" : pct(n, r.visits) }
								})
							})] }, k);
						})
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("dl", {
						className: "mt-4 grid grid-cols-2 gap-2 text-sm sm:grid-cols-3",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
								className: "text-xs text-muted-foreground",
								children: "Failed saves"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
								className: "font-semibold",
								children: r.submitFails
							})] }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
								className: "text-xs text-muted-foreground",
								children: "Visits with a page crash"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
								className: "font-semibold",
								children: r.crashVisits
							})] }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
								className: "text-xs text-muted-foreground",
								children: "Main content shown (p75)"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
								className: "font-semibold",
								children: r.speed.lcp ? `${(r.speed.lcp / 1e3).toFixed(1)}s` : "–"
							})] }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
								className: "text-xs text-muted-foreground",
								children: "First paint (p75)"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
								className: "font-semibold",
								children: r.speed.fcp ? `${(r.speed.fcp / 1e3).toFixed(1)}s` : "–"
							})] }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
								className: "text-xs text-muted-foreground",
								children: "Layout jumps (p75)"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
								className: "font-semibold",
								children: r.speed.cls ?? "–"
							})] })
						]
					})]
				}, ver))
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "grid gap-4 md:grid-cols-2",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Card, {
						title: "How far visits scrolled",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Table, { pick: (r) => Object.fromEntries(Object.entries(r.scroll).map(([k, v]) => [`${k}% of page`, v])) })
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Card, {
						title: "Sections seen",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Table, { pick: (r) => r.sections })
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Card, {
						title: "Taps and clicks",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Table, { pick: (r) => r.clicks })
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Card, {
						title: "Form errors (field and reason)",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Table, { pick: (r) => r.fieldErrors })
					})
				]
			})] })
		]
	});
}
var date = (value) => new Date(value).toLocaleString("en-IN", {
	day: "numeric",
	month: "short",
	hour: "2-digit",
	minute: "2-digit",
	timeZone: "Asia/Kolkata"
});
function AdminChats() {
	const { user, roles, loading } = useSession();
	const isAdmin = roles.includes("admin");
	const [chats, setChats] = (0, import_react.useState)([]);
	const [selectedId, setSelectedId] = (0, import_react.useState)(null);
	const [search, setSearch] = (0, import_react.useState)("");
	const [filter, setFilter] = (0, import_react.useState)("all");
	const [error, setError] = (0, import_react.useState)("");
	const [refreshing, setRefreshing] = (0, import_react.useState)(false);
	const [loaded, setLoaded] = (0, import_react.useState)(false);
	const [lastUpdated, setLastUpdated] = (0, import_react.useState)("");
	const [dateRange, setDateRange] = (0, import_react.useState)({
		from: "",
		to: ""
	});
	const [source, setSource] = (0, import_react.useState)("all");
	const [view, setView] = (0, import_react.useState)("activity");
	const refresh = async () => {
		if (!isAdmin) return;
		setRefreshing(true);
		try {
			const rows = [];
			const submissions = [];
			for (let offset = 0;; offset += 500) {
				const result = await supabase.from("sourcing_chats").select("id,title,status,contact,updated_at,created_at,transcript,brief,submission_id,session_id").order("updated_at", { ascending: false }).range(offset, offset + 499);
				if (result.error) throw result.error;
				rows.push(...result.data ?? []);
				if ((result.data?.length ?? 0) < 500) break;
			}
			for (let offset = 0;; offset += 500) {
				const result = await supabase.from("requirement_submissions").select("id,contact,requirement,images,created_at").order("created_at", { ascending: false }).range(offset, offset + 499);
				if (result.error) throw result.error;
				submissions.push(...result.data ?? []);
				if ((result.data?.length ?? 0) < 500) break;
			}
			const linked = new Set(rows.map((row) => row.submission_id));
			const sessionIds = [...new Set(rows.map((row) => row.session_id).filter((id) => !!id))];
			const behaviour = /* @__PURE__ */ new Map();
			for (let i = 0; i < sessionIds.length; i += 100) {
				const result = await supabase.from("visitor_behaviour").select("id,viewed_designs,selected_designs,source").in("id", sessionIds.slice(i, i + 100));
				if (result.error) throw result.error;
				(result.data ?? []).forEach((row) => behaviour.set(row.id, {
					viewed: row.viewed_designs?.length ?? 0,
					used: row.selected_designs?.length ?? 0,
					source: row.source
				}));
			}
			const combined = [...rows.map((row) => ({
				...row,
				transcript: Array.isArray(row.transcript) ? row.transcript : [],
				brief: Array.isArray(row.brief) ? row.brief : [],
				source: row.session_id ? behaviour.get(row.session_id)?.source : void 0,
				cataloguesViewed: row.session_id ? behaviour.get(row.session_id)?.viewed : void 0,
				designsUsed: row.session_id ? behaviour.get(row.session_id)?.used : void 0
			})), ...submissions.filter((row) => !linked.has(row.id)).map((row) => ({
				id: row.id,
				title: row.requirement.split("\n").find((line) => line.trim() && !line.startsWith("Sourcing brief"))?.slice(0, 120) ?? "Submitted request",
				status: "submitted",
				contact: row.contact,
				updated_at: row.created_at,
				created_at: row.created_at,
				transcript: [],
				brief: [],
				requirement: row.requirement,
				images: row.images
			}))];
			setChats(combined.sort((a, b) => b.updated_at.localeCompare(a.updated_at)));
			setError("");
			setLoaded(true);
			setLastUpdated((/* @__PURE__ */ new Date()).toLocaleTimeString("en-IN"));
		} catch {
			setError("Couldn’t load chats. Please try refreshing.");
		} finally {
			setRefreshing(false);
		}
	};
	(0, import_react.useEffect)(() => {
		if (!isAdmin) return;
		refresh();
		const timer = window.setInterval(() => void refresh(), 1e4);
		return () => window.clearInterval(timer);
	}, [isAdmin]);
	if (loading) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AppShell, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
		role: "status",
		children: "Loading…"
	}) });
	if (!user) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AppShell, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SignInBox, { title: "Sign in to view chats" }) });
	if (!isAdmin) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AppShell, {
		user,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "py-12 text-center",
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ShieldCheck, { className: "mx-auto mb-4 text-primary" }),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
					className: "text-2xl font-semibold",
					children: "Administrator access required"
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "mt-2 text-muted-foreground",
					children: "Your account does not have permission to view customer chats."
				})
			]
		})
	});
	const datedChats = chats.filter((chat) => inAdminDateRange(chat.created_at, dateRange) && matchesAdminSource(chat.source, source));
	const visible = datedChats.filter((chat) => (filter === "all" || chat.status === filter) && `${chat.title} ${chat.contact ?? ""} ${chat.requirement ?? ""} ${chat.transcript.map((t) => t.query).join(" ")}`.toLowerCase().includes(search.toLowerCase()));
	const selected = visible.find((chat) => chat.id === selectedId);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AppShell, {
		user,
		isAdmin: true,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "mb-5 flex flex-wrap items-end justify-between gap-3",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
						className: "mb-1 flex items-center gap-1.5 text-xs font-semibold uppercase text-primary",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ShieldCheck, { className: "h-3.5 w-3.5" }), "Private workspace"]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
						className: "text-3xl font-bold",
						children: "Chats & visitor journeys"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
						className: "mt-1 text-sm text-muted-foreground",
						children: [chats.length, " conversation records · All times in IST"]
					})
				] }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "flex items-center gap-3",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						className: "text-xs text-muted-foreground",
						children: lastUpdated && `Updated ${lastUpdated}`
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						variant: "outline",
						size: "icon",
						onClick: () => void refresh(),
						disabled: refreshing,
						"aria-label": "Refresh chats",
						title: "Refresh chats",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RefreshCw, { className: refreshing ? "animate-spin" : "" })
					})]
				})]
			}),
			error && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				role: "alert",
				className: "mb-3 text-sm text-destructive",
				children: error
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				"aria-label": "Report date range",
				className: "mb-5 flex flex-wrap items-end gap-3 border-y border-border py-4",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "w-full sm:w-52",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
							className: "mb-1 block text-sm font-medium",
							htmlFor: "admin-source",
							children: "Traffic source"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Select, {
							value: source,
							onValueChange: (value) => {
								setSource(value);
								setSelectedId(null);
							},
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectTrigger, {
								id: "admin-source",
								"aria-label": "Visitor source",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectValue, {})
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectContent, { children: ADMIN_SOURCES.map(([value, label]) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectItem, {
								value,
								children: label
							}, value)) })]
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
						htmlFor: "admin-date-from",
						className: "mb-1 block text-sm font-medium",
						children: "From date (IST)"
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
						id: "admin-date-from",
						type: "date",
						value: dateRange.from,
						max: dateRange.to || void 0,
						onChange: (e) => {
							setDateRange((range) => ({
								...range,
								from: e.target.value
							}));
							setSelectedId(null);
						}
					})] }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
						htmlFor: "admin-date-to",
						className: "mb-1 block text-sm font-medium",
						children: "To date (IST)"
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
						id: "admin-date-to",
						type: "date",
						value: dateRange.to,
						min: dateRange.from || void 0,
						onChange: (e) => {
							setDateRange((range) => ({
								...range,
								to: e.target.value
							}));
							setSelectedId(null);
						}
					})] }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						variant: "outline",
						onClick: () => {
							const today = (/* @__PURE__ */ new Date()).toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
							setDateRange({
								from: today,
								to: today
							});
							setSelectedId(null);
						},
						children: "Today"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						variant: "ghost",
						disabled: !dateRange.from && !dateRange.to,
						onClick: () => setDateRange({
							from: "",
							to: ""
						}),
						children: "All dates"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
						className: "text-sm text-muted-foreground",
						children: [datedChats.length, " chats · by start date"]
					})
				]
			}),
			dateRange.from && dateRange.to && dateRange.from > dateRange.to && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				role: "alert",
				className: "mb-3 text-sm text-destructive",
				children: "Choose an end date on or after the start date."
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Tabs, {
				value: view,
				onValueChange: setView,
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(TabsList, {
						"aria-label": "Admin workspace views",
						className: "mb-5 grid h-auto w-full grid-cols-2 gap-1 sm:grid-cols-4 rounded-none border-b border-border bg-transparent p-0 pb-2 sm:flex sm:justify-start",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(TabsTrigger, {
								value: "activity",
								className: "gap-1 px-2 py-3 text-xs sm:gap-2 sm:px-3 sm:text-sm data-[state=active]:bg-accent data-[state=active]:text-primary",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Activity, { className: "h-4 w-4" }), "Visitor funnel"]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(TabsTrigger, {
								value: "conversations",
								className: "gap-1 px-2 py-3 text-xs sm:gap-2 sm:px-3 sm:text-sm data-[state=active]:bg-accent data-[state=active]:text-primary",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageSquare, { className: "h-4 w-4" }), "Conversations"]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(TabsTrigger, {
								value: "insights",
								className: "gap-1 px-2 py-3 text-xs sm:gap-2 sm:px-3 sm:text-sm data-[state=active]:bg-accent data-[state=active]:text-primary",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ChartColumn, { className: "h-4 w-4" }), "Chat insights"]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(TabsTrigger, {
								value: "landing",
								className: "gap-1 px-2 py-3 text-xs sm:gap-2 sm:px-3 sm:text-sm data-[state=active]:bg-accent data-[state=active]:text-primary",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(LayoutTemplate, { className: "h-4 w-4" }), "Landing pages"]
							})
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TabsContent, {
						value: "activity",
						forceMount: true,
						className: "data-[state=inactive]:hidden",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(VisitorAnalytics, {
							dateRange,
							sourceFilter: source,
							onSourceChange: (value) => {
								setSource(value);
								setSelectedId(null);
							},
							sessionId: chats.find((chat) => chat.id === selectedId)?.session_id
						})
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TabsContent, {
						value: "landing",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(LpAnalytics, {
							dateRange,
							sourceFilter: source
						})
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TabsContent, {
						value: "insights",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ChatAnalytics, { chats: datedChats })
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(TabsContent, {
						value: "conversations",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "mb-4 flex flex-wrap items-center justify-between gap-3",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Tabs, {
								value: filter,
								onValueChange: setFilter,
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(TabsList, { children: [
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TabsTrigger, {
										value: "all",
										children: "All records"
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TabsTrigger, {
										value: "ongoing",
										children: "Not submitted"
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TabsTrigger, {
										value: "submitted",
										children: "Enquiry saved"
									})
								] })
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "relative w-full sm:w-72",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Search, { className: "absolute left-3 top-3 h-4 w-4 text-muted-foreground" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
									value: search,
									onChange: (e) => setSearch(e.target.value),
									placeholder: "Search chats or contact…",
									"aria-label": "Search chats",
									className: "pl-9"
								})]
							})]
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "grid min-h-[600px] overflow-hidden rounded-lg border border-border bg-background md:grid-cols-[300px_minmax(0,1fr)]",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("aside", {
								"aria-label": "Chat list",
								className: `max-h-[750px] overflow-y-auto border-border md:border-r ${selected ? "hidden md:block" : ""}`,
								children: [!visible.length && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "p-6 text-sm text-muted-foreground",
									children: !loaded ? "Loading chats…" : search || filter !== "all" ? "No matching chats." : "No chats yet."
								}), visible.map((chat) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
									variant: "ghost",
									onClick: () => setSelectedId(chat.id),
									className: `h-auto w-full justify-start rounded-none border-b border-border p-4 text-left ${selectedId === chat.id ? "bg-accent" : ""}`,
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
										className: "block min-w-0 w-full",
										children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
												className: "mb-2 flex items-center justify-between gap-2 text-xs",
												children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
													className: chat.status === "submitted" ? "text-primary" : "text-muted-foreground",
													children: chat.status === "submitted" ? "Enquiry saved" : "Not submitted"
												}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
													className: "font-normal text-muted-foreground",
													children: date(chat.updated_at)
												})]
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
												className: "block whitespace-normal break-words text-sm font-semibold",
												children: chat.title
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
												className: "mt-2 block truncate text-xs font-normal text-muted-foreground",
												children: chat.contact ?? "Contact not shared"
											})
										]
									})
								}, chat.id))]
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
								"aria-label": "Conversation",
								className: `min-w-0 ${selected ? "" : "hidden md:flex md:items-center md:justify-center"}`,
								children: !selected ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									className: "p-8 text-center text-muted-foreground",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageSquare, { className: "mx-auto mb-3 h-8 w-8" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { children: "Select a conversation to view its messages" })]
								}) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("header", {
									className: "border-b border-border p-4",
									children: [
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
											variant: "ghost",
											size: "sm",
											className: "mb-2 md:hidden",
											onClick: () => setSelectedId(null),
											children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowLeft, {}), "All chats"]
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
											className: "break-words text-lg font-semibold",
											children: selected.title
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
											className: "mt-2 flex flex-wrap items-center gap-3 text-xs text-muted-foreground",
											children: [
												/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", { children: ["Started ", date(selected.created_at)] }),
												(() => {
													const st = chatStats(selected);
													return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", { children: [
														st.messages,
														" messages · ",
														st.photos,
														" photos · ",
														st.questions,
														" questions asked · ",
														st.briefFields,
														" details · ",
														st.minutes,
														" min · last recorded: ",
														st.lastStage
													] });
												})(),
												selected.cataloguesViewed !== void 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", { children: [
													selected.cataloguesViewed,
													" catalogues viewed · ",
													selected.designsUsed ?? 0,
													" designs used"
												] }),
												selected.session_id && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
													variant: "outline",
													size: "sm",
													onClick: () => setView("activity"),
													children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Activity, { className: "h-3.5 w-3.5" }), "View visit journey"]
												}),
												selected.contact && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
													className: "flex items-center gap-1 text-primary",
													href: `tel:${selected.contact.replace(/[^+\d]/g, "")}`,
													children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Phone, { className: "h-3 w-3" }), selected.contact]
												})
											]
										})
									]
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									className: "max-h-[650px] space-y-5 overflow-y-auto p-4 sm:p-6",
									children: [
										selected.brief.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("details", {
											className: "border-b border-border pb-4",
											children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("summary", {
												className: "cursor-pointer text-sm font-semibold",
												children: "Packaging brief"
											}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dl", {
												className: "mt-3 space-y-2 text-sm",
												children: selected.brief.map((field) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
													className: "text-xs text-muted-foreground",
													children: BRIEF_LABELS[field.topic] ?? field.topic
												}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
													className: "break-words",
													children: field.value
												})] }, field.topic))
											})]
										}),
										selected.requirement && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
												className: "text-xs text-muted-foreground",
												children: "Saved request · no conversation transcript available."
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
												className: "whitespace-pre-wrap break-words text-sm leading-relaxed",
												children: selected.requirement
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Photos, { images: selected.images })
										] }),
										selected.transcript.map((turn, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
											className: "space-y-3",
											children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
												className: "ml-auto max-w-[90%] rounded-lg bg-accent p-3",
												children: [
													/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
														className: "mb-1 text-xs font-semibold text-primary",
														children: "Customer"
													}),
													/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
														className: "whitespace-pre-wrap break-words text-sm",
														children: turn.query
													}),
													/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Photos, { images: turn.images })
												]
											}), (turn.assistantMessage || turn.questions?.length || turn.followUp) && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
												className: "mr-auto max-w-[95%] rounded-lg border border-border p-3",
												children: [
													/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
														className: "mb-1 text-xs font-semibold text-muted-foreground",
														children: "Snaplogo"
													}),
													turn.assistantMessage && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
														className: "whitespace-pre-wrap break-words text-sm leading-relaxed",
														children: turn.assistantMessage
													}),
													turn.questions?.map((question) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
														className: "mt-2 text-sm",
														children: question.question
													}, question.topic)),
													turn.followUp && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
														className: "mt-2 text-sm",
														children: turn.followUp === "design" ? "Do you have any design with you? (optional)" : "We’ll take your requirements to our manufacturer network and share quotations from multiple manufacturers within 6 hours. Kindly share your phone number to keep you updated."
													})
												]
											})]
										}, i))
									]
								})] })
							})]
						})]
					})
				]
			})
		]
	});
}
function Photos({ images }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "mt-2 flex flex-wrap gap-2",
		children: images?.map((image, i) => /^data:image\/(jpeg|png|webp);base64,/.test(image) ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
			href: image,
			download: `reference-${i + 1}.jpg`,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
				src: image,
				alt: `Reference ${i + 1}`,
				className: "h-24 w-24 rounded border border-border object-contain"
			})
		}, i) : null)
	});
}
//#endregion
export { AdminChats as t };
