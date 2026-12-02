import { i as __toESM } from "../_runtime.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { t as Link$1 } from "./router-compat-CAufiT0y.mjs";
import { D as MessageSquare, gt as ArrowRight, st as Check, y as Plus } from "../_libs/lucide-react.mjs";
import { d as readSaved } from "./sourcing-BsioEI0I.mjs";
import { l as createServerFn } from "./createServerFn-yTfeHp1H.mjs";
import { t as createSsrRpc } from "./createSsrRpc-DPjPABiU.mjs";
import { l as stringType, o as numberType, s as objectType } from "../_libs/zod.mjs";
import { t as Logo } from "./Logo-h-5vqPwg.mjs";
import { n as usableRedditClickId } from "./reddit-click-id-CpvbHeBQ.mjs";
import { i as recordSourcingLead, n as consumeConversion, t as SourcingBrief } from "./SourcingBrief-Bhc5a0Ob.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/sourcing.thank-you-BCgcY4tJ.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
function readRedditClickId(storage) {
	try {
		const saved = storage.getItem("rdt_cid");
		const clickId = usableRedditClickId(saved);
		if (saved !== null && !clickId) storage.removeItem("rdt_cid");
		return clickId;
	} catch {
		return;
	}
}
var Body = objectType({
	conversionId: stringType().min(1).max(100),
	submissionId: stringType().uuid(),
	clickId: stringType().max(500).optional(),
	screen: objectType({
		width: numberType().int().positive(),
		height: numberType().int().positive()
	}).optional()
}).strict();
var reportRedditLead = createServerFn({ method: "POST" }).inputValidator(Body).handler(createSsrRpc("d4a92b4f19cd1811dd9af5a22da135bf8d97d754fbfade114cf25f10b8e47f78"));
var THANKYOU_KEY = "snaplogo.sourcing.thankyou";
/** Post-submission landing page — the URL used as the Google Ads conversion goal. */
function SourcingThankYou() {
	const [payload] = (0, import_react.useState)(() => readSaved(THANKYOU_KEY, null));
	const phone = payload?.phone?.trim() ?? "";
	const phoneDisplay = phone.startsWith("+") ? phone : phone ? `+91 ${phone}` : "";
	(0, import_react.useEffect)(() => {
		try {
			localStorage.removeItem(THANKYOU_KEY);
		} catch {}
		if (payload?.leadId && consumeConversion(payload.leadId) && recordSourcingLead(payload.leadId, true)) {
			window.gtag?.("event", "page_view", { page_path: "/sourcing/thank-you" });
			const w = window;
			w.rdt?.("track", "PageVisit");
			w.rdt?.("track", "Lead", { conversionId: payload.leadId });
			let clickId;
			try {
				clickId = readRedditClickId(localStorage);
			} catch {}
			if (payload.submissionId) reportRedditLead({ data: {
				conversionId: payload.leadId,
				submissionId: payload.submissionId,
				clickId,
				screen: {
					width: screen.width,
					height: screen.height
				}
			} }).catch(() => {});
		}
	}, []);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "theme-sourcing min-h-screen bg-background text-foreground",
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("header", {
			className: "border-b border-border/60 bg-card/80",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "mx-auto flex max-w-[900px] items-center px-5 py-4 md:px-10",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
					to: "/",
					className: "flex items-center",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Logo, {})
				})
			})
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("main", {
			className: "mx-auto max-w-[860px] px-5 py-10 md:px-10 md:py-14",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
				className: "sourcing-composer rounded-2xl border border-border bg-card p-6 md:p-8",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "flex items-start gap-4",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-[hsl(var(--sourcing-success))] text-white shadow-sm",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, { className: "h-6 w-6" })
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "min-w-0 flex-1",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
									className: "text-2xl font-semibold tracking-tight",
									children: "Your sourcing brief is submitted"
								}),
								phoneDisplay && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
									className: "mt-3 flex flex-wrap items-center gap-2 text-sm text-muted-foreground",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "We’ll message you on" }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
										className: "inline-flex items-center gap-1.5 rounded-full border border-border bg-background px-3 py-1 text-sm font-semibold text-foreground",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageSquare, { className: "h-3.5 w-3.5 text-[hsl(var(--sourcing-success))]" }), phoneDisplay]
									})]
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
									className: "mt-3 max-w-xl text-sm leading-relaxed text-muted-foreground",
									children: [
										"Shortlisting from ",
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
											className: "font-semibold text-foreground",
											children: "40+ vetted manufacturers"
										}),
										" — quotations ",
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
											className: "font-semibold text-foreground",
											children: "within 6 hours"
										}),
										"."
									]
								})
							]
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
						"aria-label": "What happens next",
						className: "mt-8 grid gap-4 rounded-xl border border-border/70 bg-background/60 p-4 sm:grid-cols-3 md:p-5",
						children: [
							[
								true,
								"Brief received",
								"With our sourcing team"
							],
							[
								false,
								"Manufacturer matching",
								"From 40+ vetted makers"
							],
							[
								false,
								"Quote on WhatsApp",
								"Details & pricing in 6 hrs"
							]
						].map(([done, label, sub], i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
							className: "flex items-start gap-3",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								className: `flex h-8 w-8 shrink-0 items-center justify-center rounded-full border text-xs font-semibold ${done ? "border-transparent bg-[hsl(var(--sourcing-success))] text-white" : "border-border bg-card text-muted-foreground"}`,
								children: done ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, { className: "h-4 w-4" }) : i + 1
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
								className: "min-w-0",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "block text-sm font-semibold",
									children: label
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "mt-0.5 block text-xs leading-relaxed text-muted-foreground",
									children: sub
								})]
							})]
						}, label))
					}),
					payload && payload.brief.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SourcingBrief, {
						fields: payload.brief,
						submitted: true
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
						href: "https://chat.whatsapp.com/I0vypMLz6bEKIeViw8rwh6",
						target: "_blank",
						rel: "noopener noreferrer",
						onClick: () => window.__lovableEvents?.track?.("project.whatsapp_group_opened", { placement: "thank_you" }),
						className: "group mt-6 flex flex-col gap-3 rounded-2xl border border-[hsl(var(--sourcing-success)/0.25)] bg-[hsl(var(--sourcing-success)/0.06)] px-3.5 py-3 text-left transition-colors hover:bg-[hsl(var(--sourcing-success)/0.1)] sm:flex-row sm:items-center sm:gap-3 sm:px-5",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
							className: "flex min-w-0 items-center gap-3",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								className: "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[hsl(var(--sourcing-success))] text-white",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageSquare, { className: "h-5 w-5" })
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
								className: "min-w-0 flex-1",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "block text-sm font-semibold leading-snug text-foreground sm:text-[15px]",
									children: "While you wait — join the Brands and Manufacturers Group"
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
									className: "mt-0.5 flex items-center gap-1.5 text-xs text-muted-foreground",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "h-1.5 w-1.5 rounded-full bg-[hsl(var(--sourcing-success))]" }), "100+ Brands · 20+ Manufacturers"]
								})]
							})]
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
							className: "flex h-9 w-full shrink-0 items-center justify-center gap-1 rounded-full bg-[hsl(var(--sourcing-success))] px-4 text-xs font-bold uppercase tracking-wide text-white sm:w-auto",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "sm:hidden",
									children: "Join free on WhatsApp"
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "hidden sm:inline",
									children: "Join WhatsApp community"
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, { className: "h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" })
							]
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: "mt-6 flex flex-col gap-3 sm:flex-row",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							asChild: true,
							className: "rounded-full sm:flex-none",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
								to: "/",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Plus, {}), "New sourcing request"]
							})
						})
					})
				]
			})
		})]
	});
}
var SplitComponent = SourcingThankYou;
//#endregion
export { SplitComponent as component };
